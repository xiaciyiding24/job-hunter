# -*- coding: utf-8 -*-
"""Offer comparison: normalise total compensation and score options.

Every number comes from the user's offers. Missing values stay missing: the
comparison excludes an unknown dimension and reports the reduced coverage
instead of filling in a market average.
"""
from __future__ import annotations

import re

from .profile import expected_annual, normalize_profile
from .util import clamp, compact, data_dir, load_json, parse_salary, today_iso

_RUBRIC = None


def rubric():
    global _RUBRIC
    if _RUBRIC is None:
        _RUBRIC = load_json(data_dir() / "offer_rubric.json", {}) or {}
    return _RUBRIC


def _num(value):
    """Parse a money/number field; return None when absent or unreadable."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = compact(value).lower().replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)\s*(k|千|万|w)?", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2)
    if unit in ("k", "千"):
        number *= 1000
    elif unit in ("万", "w"):
        number *= 10000
    return number


def _rating(offer, key):
    ratings = offer.get("ratings") or {}
    value = ratings.get(key) if isinstance(ratings, dict) else None
    if value is None:
        value = offer.get(key)
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if not 1 <= value <= 5:
        return None
    return value


def _commute_score(offer):
    rating = _rating(offer, "commute")
    if rating is not None:
        return rating * 20
    minutes = _num(offer.get("commute_minutes"))
    if minutes is None:
        return None
    if minutes <= 30:
        return 100.0
    if minutes <= 45:
        return 85.0
    if minutes <= 60:
        return 65.0
    if minutes <= 90:
        return 40.0
    return 15.0


def normalize_offer(offer, index=0):
    """Return a normalised offer record; never invents a missing amount."""
    offer = offer or {}
    salary = parse_salary(offer.get("salary_text") or "")
    monthly = _num(offer.get("base_monthly"))
    if monthly is None:
        monthly = _num(offer.get("monthly"))
    estimated = False
    if monthly is None:
        low, high = salary.get("min_monthly"), salary.get("max_monthly")
        if low and high:
            monthly, estimated = (low + high) / 2, True
        elif high:
            monthly = high
            estimated = True
    months = _num(offer.get("months")) or salary.get("months") or 12
    base_annual = _num(offer.get("base_annual"))
    if base_annual is None and monthly is not None:
        base_annual = monthly * months

    bonus_months = _num(offer.get("bonus_months"))
    bonus_annual = _num(offer.get("bonus_annual"))
    if bonus_annual is None and monthly is not None and bonus_months is not None:
        bonus_annual = monthly * bonus_months

    allowance = _num(offer.get("allowance_annual"))
    sign_on = _num(offer.get("sign_on"))
    equity = _num(offer.get("equity_annual"))
    probation_ratio = _num(offer.get("probation_ratio"))
    if probation_ratio is not None and probation_ratio > 1:
        probation_ratio = probation_ratio / 100.0
    if probation_ratio is None:
        probation_ratio = 1.0

    missing = []
    if base_annual is None:
        missing.append("月薪/年薪")
    if bonus_annual is None:
        missing.append("奖金口径")
    if allowance is None:
        missing.append("补贴")
    if sign_on is None:
        missing.append("签字费")
    if equity is None:
        missing.append("股权/期权")

    known = [x for x in (base_annual, bonus_annual, allowance, equity) if x is not None]
    ongoing = sum(known) if base_annual is not None else None
    first_year = (ongoing + (sign_on or 0)) if ongoing is not None else None
    cash = None
    if ongoing is not None:
        cash = (base_annual or 0) + (bonus_annual or 0) + (allowance or 0) + (sign_on or 0)
    cash_ratio = round(cash / first_year, 3) if cash is not None and first_year else None

    labels = {
        "total": "总包", "cash": "现金占比", "growth": "成长", "team": "团队",
        "stability": "稳定性", "commute": "通勤与地点", "workload": "工作强度",
        "risk": "条款与合规",
    }
    raw = {
        "total": ongoing,
        "cash": cash_ratio,
        "growth": _rating(offer, "growth"),
        "team": _rating(offer, "team"),
        "stability": _rating(offer, "stability"),
        "commute": _commute_score(offer),
        "workload": _rating(offer, "workload"),
        "risk": _rating(offer, "risk"),
    }
    return {
        "index": index,
        "company": compact(offer.get("company")) or "（未填写公司）",
        "title": compact(offer.get("title")) or "（未填写岗位）",
        "location": compact(offer.get("location")),
        "currency": compact(offer.get("currency")) or "CNY",
        "monthly": monthly,
        "monthly_estimated": estimated,
        "months": months,
        "base_annual": base_annual,
        "bonus_annual": bonus_annual,
        "allowance_annual": allowance,
        "sign_on": sign_on,
        "equity_annual": equity,
        "probation_ratio": probation_ratio,
        "total_ongoing": ongoing,
        "total_first_year": first_year,
        "cash_annual": cash,
        "cash_ratio": cash_ratio,
        "raw": raw,
        "labels": labels,
        "missing": missing,
        "notes": compact(offer.get("notes")),
    }


def _weights(overrides=None):
    base = {d["id"]: float(d.get("weight", 0)) for d in rubric().get("dimensions", [])}
    for key, value in (overrides or {}).items():
        if key in base:
            try:
                base[key] = max(0.0, float(value))
            except (TypeError, ValueError):
                continue
    return base


def _score_offers(offers, weights):
    known_totals = [o["total_ongoing"] for o in offers if o["total_ongoing"]]
    max_total = max(known_totals) if known_totals else None
    for offer in offers:
        dims = {}
        for key, weight in weights.items():
            if weight <= 0:
                continue
            value = offer["raw"].get(key)
            if value is None:
                continue
            if key == "total":
                score = 100.0 * value / max_total if max_total else 0.0
            elif key == "cash":
                score = clamp(value, 0.0, 1.0) * 100.0
            elif key == "commute":
                score = clamp(value, 0.0, 100.0)
            else:
                score = clamp(value * 20.0, 0.0, 100.0)
            dims[key] = {"score": round(score, 1), "weight": weight,
                         "label": offer["labels"].get(key, key)}
        total_weight = sum(x["weight"] for x in dims.values())
        offer["dimensions"] = dims
        offer["weight_coverage"] = round(total_weight, 1)
        offer["score"] = round(
            sum(x["score"] * x["weight"] for x in dims.values()) / total_weight, 1
        ) if total_weight else 0.0
    return offers


def _flags(offer, profile):
    flags = []
    if offer["total_ongoing"] is None:
        flags.append("总包无法计算：缺少年薪或月薪，先向 HR 确认")
    if offer["cash_ratio"] is not None and offer["cash_ratio"] < 0.7:
        flags.append("现金占比 %d%%：奖金/股权占比偏高，兑现存在不确定性"
                     % round(offer["cash_ratio"] * 100))
    if offer["sign_on"]:
        flags.append("签字费需确认服务期、追回条款与发放时点")
    if offer["equity_annual"]:
        flags.append("股权/期权需确认授予数量、行权价、成熟与回购规则")
    if offer["monthly_estimated"]:
        flags.append("月薪来自区间，按中位数估算；签约前以书面 offer 的固定月薪替换")
    if offer["probation_ratio"] < 1:
        flags.append("试用期按 %d%% 计薪，确认试用期时长与转正标准"
                     % round(offer["probation_ratio"] * 100))
    if not offer["location"]:
        flags.append("工作地点未提供：确认通勤、落户与出差要求")
    emin, emax = expected_annual(profile or {})
    if emin and offer["total_ongoing"]:
        gap = offer["total_ongoing"] - emin
        if gap < 0:
            flags.append("总包低于期望下限约 %d%%" % round(-gap / emin * 100))
        else:
            flags.append("总包高于期望下限约 %d%%" % round(gap / emin * 100))
    return flags


def compare(offers, profile=None, weights=None):
    """Compare offers and return a ranked, explainable table."""
    if not isinstance(offers, list) or not offers:
        raise ValueError("offers 至少需要一条")
    if len(offers) > 12:
        raise ValueError("一次最多比较 12 条 offer")
    normalised = [normalize_offer(item, i) for i, item in enumerate(offers)]
    effective = _weights(weights)
    _score_offers(normalised, effective)
    for offer in normalised:
        offer["flags"] = _flags(offer, profile)
    ranked = sorted(normalised, key=lambda o: (-o["score"], -(o["total_first_year"] or 0),
                                               o["company"]))
    for rank, offer in enumerate(ranked, 1):
        offer["rank"] = rank
    result = {
        "generated": today_iso(),
        "count": len(normalised),
        "weights": {k: round(v, 1) for k, v in effective.items()},
        "offers": ranked,
        "ranking": [{"rank": o["rank"], "company": o["company"], "title": o["title"],
                     "score": o["score"], "total_first_year": o["total_first_year"],
                     "total_ongoing": o["total_ongoing"], "coverage": o["weight_coverage"]}
                    for o in ranked],
        "questions": list(rubric().get("questions") or []),
        "notice": ("评分只用于帮助排序，不替你做决定。缺失项不参与评分，覆盖率越低结论越弱；"
                   "所有金额以书面 offer 与合同为准。"),
        "disclaimer": "不提供市场薪资行情；如需对比市场区间，必须由你提供带来源与样本量的数据。",
    }
    result["markdown"] = render(result)
    return result


def render(result):
    lines = ["## Offer 对比", ""]
    lines.append("> %s" % result.get("notice", ""))
    lines.append("")
    lines.append("| 排名 | 公司 | 岗位 | 首年总包 | 长期总包 | 现金占比 | 评分 | 覆盖率 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for offer in result.get("offers") or []:
        first = offer["total_first_year"]
        ongoing = offer["total_ongoing"]
        cash = offer["cash_ratio"]
        lines.append("| %d | %s | %s | %s | %s | %s | %.1f | %d%% |" % (
            offer.get("rank", 0),
            offer["company"].replace("|", "/"),
            offer["title"].replace("|", "/"),
            ("%d" % first) if first is not None else "未知",
            ("%d" % ongoing) if ongoing is not None else "未知",
            ("%d%%" % round(cash * 100)) if cash is not None else "未知",
            offer.get("score", 0), round(offer.get("weight_coverage", 0))))
    lines.append("")
    for offer in result.get("offers") or []:
        lines.append("### %d. %s · %s" % (offer.get("rank", 0), offer["company"],
                                          offer["title"]))
        lines.append("")
        if offer["dimensions"]:
            lines.append("| 维度 | 得分 | 权重 |")
            lines.append("| --- | --- | --- |")
            for item in offer["dimensions"].values():
                lines.append("| %s | %.1f | %s |" % (item["label"], item["score"], item["weight"]))
            lines.append("")
        if offer["missing"]:
            lines.append("- 未提供：%s" % "、".join(offer["missing"]))
        for flag in offer.get("flags") or []:
            lines.append("- %s" % flag)
        if offer.get("notes"):
            lines.append("- 备注：%s" % offer["notes"])
        lines.append("")
    if result.get("questions"):
        lines.append("### 签约前必须问清")
        lines.append("")
        for q in result["questions"]:
            lines.append("- %s" % q)
        lines.append("")
    lines.append("> %s" % result.get("disclaimer", ""))
    return "\n".join(lines).strip() + "\n"


# LOGGING_AND_COMMENTS_DECISIONS
# No logging: results contain compensation data and are returned to the caller only.
# Missing amounts are None, never zero, because a zero would silently rank an
# unknown offer last and look like evidence. Weights are renormalised over the
# dimensions that actually have data, and coverage is reported so a score built on
# two of eight dimensions is not mistaken for a complete comparison.
