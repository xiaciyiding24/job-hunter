# -*- coding: utf-8 -*-
"""Shared helpers: text normalisation, JSON IO, salary/date parsing, ids."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path

FULLWIDTH = str.maketrans(
    "０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
    "ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ－～．％Ｋ",
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz-~.%K",
)


def now_iso() -> str:
    return _dt.datetime.now().replace(microsecond=0).isoformat()


def today_iso() -> str:
    return _dt.date.today().isoformat()


def norm_text(value) -> str:
    """Lower-case, half-width, collapse spaces. Keeps CJK intact."""
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).translate(FULLWIDTH)
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return text.strip().lower()


def norm_key(value) -> str:
    """Aggressive key for fuzzy comparisons: letters/digits/CJK only."""
    return re.sub(r"[\s\-_/·,，。.;；:：()（）\[\]【】]+", "", norm_text(value))


def compact(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def clamp(value, low, high):
    return max(low, min(high, value))


def stable_id(*parts, length: int = 12) -> str:
    raw = "\u0001".join(compact(p) for p in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]


def load_json(path, default=None):
    p = Path(path)
    if not p.is_file():
        return default
    with p.open(encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path, data, indent=2) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=indent)
            fh.write("\n")
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return p


def read_text(path) -> str:
    return Path(path).read_text(encoding="utf-8")


def write_text(path, content) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def data_dir() -> Path:
    override = os.environ.get("JOB_HUNTER_DATA_DIR")
    if override:
        return Path(override)
    return Path(__file__).resolve().parent.parent / "data"


def home_dir() -> Path:
    override = os.environ.get("JOB_HUNTER_HOME")
    if override:
        return Path(override)
    return Path.home() / ".job_hunter"


def parse_date(value):
    """Return (year, month) from common Chinese/ISO date strings, else (None, None)."""
    if value is None or value == "":
        return None, None
    if isinstance(value, (int, float)):
        year = int(value)
        return (year if 1900 < year < 2100 else None), None
    text = norm_text(value)
    m = re.search(r"(19|20)\d{2}", text)
    if not m:
        return None, None
    year = int(m.group(0))
    rest = text[m.end():]
    mm = re.search(r"(?:[-/.年]\s*)(1[0-2]|0?[1-9])(?:\s*月|[^\d]|$)", rest)
    if not mm:
        mm = re.search(r"^(1[0-2]|0?[1-9])(?:\s*月|[^\d]|$)", rest)
    month = int(mm.group(1)) if mm else None
    return year, month


def month_index(year, month):
    if not year:
        return None
    return year * 12 + (month or 6) - 1


def years_between(start, end, now=None):
    sy, sm = parse_date(start)
    if not sy:
        return 0.0
    ey, em = parse_date(end)
    if not ey:
        now = now or _dt.date.today()
        ey, em = now.year, now.month
    months = max(0, month_index(ey, em) - month_index(sy, sm or 1))
    return round(months / 12.0, 1)


def days_between(start_iso, end_iso):
    a = _dt.date.fromisoformat(start_iso)
    b = _dt.date.fromisoformat(end_iso)
    return (b - a).days


def add_days(iso_date, days):
    return (_dt.date.fromisoformat(iso_date) + _dt.timedelta(days=days)).isoformat()


def parse_salary(text):
    """Normalise Chinese salary strings into monthly/annual ranges.

    Returns a dict with raw/kind/min_monthly/max_monthly/months/annual_min/
    annual_max/negotiable. Missing numbers stay None; never guess.
    """
    raw = compact(text)
    out = {
        "raw": raw,
        "kind": "unknown",
        "min_monthly": None,
        "max_monthly": None,
        "months": 12,
        "annual_min": None,
        "annual_max": None,
        "negotiable": False,
        "currency": "CNY",
    }
    if not raw:
        return out
    low = norm_text(raw)
    if re.search(r"面议|面谈|薪资面议|negotiable", low):
        out["negotiable"] = True
        out["kind"] = "negotiable"
        return out

    months_m = re.search(r"[·xX*×]\s*(1[2-9]|20)\s*薪", low)
    if months_m:
        out["months"] = int(months_m.group(1))

    def nums(segment):
        seg = segment.replace(",", "")
        found = re.findall(r"\d+(?:\.\d+)?", seg)
        return [float(x) for x in found]

    # annual in 万: 20-40万/年, 年薪30万, 年薪30-50万
    annual_wan = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|~|至)\s*(\d+(?:\.\d+)?)\s*万(?:元)?\s*/?\s*年", low)
    annual_prefix = re.search(r"年(?:薪|包)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(?:-|~|至)\s*(\d+(?:\.\d+)?)\s*万", low)
    annual_one = re.search(r"年(?:薪|包)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*万", low)
    if annual_wan or annual_prefix:
        match = annual_wan or annual_prefix
        lo, hi = float(match.group(1)), float(match.group(2))
        out.update(kind="annual", min_monthly=round(lo * 10000 / 12), max_monthly=round(hi * 10000 / 12),
                   annual_min=int(lo * 10000), annual_max=int(hi * 10000))
        return out
    if annual_one:
        v = float(annual_one.group(1)) * 10000
        out.update(kind="annual", min_monthly=round(v / 12), max_monthly=round(v / 12),
                   annual_min=int(v), annual_max=int(v))
        return out

    # daily / hourly
    daily = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|~|至)\s*(\d+(?:\.\d+)?)\s*元?\s*/?\s*(?:天|日)", low)
    if daily:
        lo, hi = float(daily.group(1)), float(daily.group(2))
        out.update(kind="daily", min_monthly=round(lo * 21.75), max_monthly=round(hi * 21.75),
                   annual_min=round(lo * 21.75 * 12), annual_max=round(hi * 21.75 * 12))
        return out
    hourly = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|~|至)\s*(\d+(?:\.\d+)?)\s*元?\s*/?\s*(?:小时|时)", low)
    if hourly:
        lo, hi = float(hourly.group(1)), float(hourly.group(2))
        out.update(kind="hourly", min_monthly=round(lo * 174), max_monthly=round(hi * 174),
                   annual_min=round(lo * 174 * 12), annual_max=round(hi * 174 * 12))
        return out
    hourly_one = re.search(r"(\d+(?:\.\d+)?)\s*元?\s*/\s*(?:小时|时)", low)
    if hourly_one:
        v = float(hourly_one.group(1))
        out.update(kind="hourly", min_monthly=round(v * 174), max_monthly=round(v * 174),
                   annual_min=round(v * 174 * 12), annual_max=round(v * 174 * 12))
        return out

    # monthly K / 千 / 万 / 元
    span = re.search(r"(\d+(?:\.\d+)?)\s*(k|千|万|元)?\s*(?:-|~|至)\s*(\d+(?:\.\d+)?)\s*(k|千|万|元)?", low)
    if span:
        lo, lo_unit, hi, hi_unit = span.group(1), span.group(2), span.group(3), span.group(4)
        unit = lo_unit or hi_unit or ""
        lo_v, hi_v = float(lo), float(hi)
        if unit in ("k", "千"):
            lo_v, hi_v = lo_v * 1000, hi_v * 1000
        elif unit == "万":
            lo_v, hi_v = lo_v * 10000, hi_v * 10000
        if 500 <= lo_v <= 500000 and 500 <= hi_v <= 500000:
            out.update(kind="monthly", min_monthly=int(lo_v), max_monthly=int(hi_v),
                       annual_min=int(lo_v * out["months"]), annual_max=int(hi_v * out["months"]))
            return out

    single = re.search(r"(\d+(?:\.\d+)?)\s*(k|千|万)\b", low)
    if single:
        v = float(single.group(1))
        unit = single.group(2)
        v = v * (1000 if unit in ("k", "千") else 10000)
        if 500 <= v <= 500000:
            out.update(kind="monthly", min_monthly=int(v), max_monthly=int(v),
                       annual_min=int(v * out["months"]), annual_max=int(v * out["months"]))
            return out
    return out


def salary_band(salary):
    """Human display for parsed salary."""
    if not salary:
        return "未提供"
    if salary.get("negotiable"):
        return "面议"
    lo, hi = salary.get("min_monthly"), salary.get("max_monthly")
    if lo is None and hi is None:
        return "未提供"
    months = salary.get("months", 12)
    suffix = "·%d薪" % months if months != 12 else ""
    if lo is None:
        return "≤%dK%s" % (round(hi / 1000), suffix)
    if hi is None or lo == hi:
        return "%dK%s" % (round(lo / 1000), suffix)
    return "%d-%dK%s" % (round(lo / 1000), round(hi / 1000), suffix)


def salary_overlap(expected_min, expected_max, job):
    """Return (ratio 0..1, note). Uses annual figures when available."""
    jmin = job.get("annual_min")
    jmax = job.get("annual_max")
    if not expected_min and not expected_max:
        return None, "期望薪资未填写"
    if jmin is None and jmax is None:
        return None, "岗位薪资未披露"
    emin = expected_min or expected_max or 0
    emax = expected_max or expected_min or emin
    jlo = jmin if jmin is not None else jmax
    jhi = jmax if jmax is not None else jmin
    if jhi < emin * 0.8:
        return 0.0, "岗位上限低于期望下限 20% 以上"
    if jlo >= emin and (jhi >= emax or emax == 0):
        return 1.0, "岗位区间覆盖期望区间"
    if jlo >= emin * 0.9:
        return 0.8, "岗位下限接近期望下限"
    if jhi >= emin:
        return 0.6, "区间有交集但下限偏低"
    return 0.3, "仅在期望下限附近有交集"


def unique(items):
    seen, out = set(), []
    for item in items or []:
        key = norm_key(item)
        if key and key not in seen:
            seen.add(key)
            out.append(compact(item))
    return out


def split_items(text):
    """Split comma/顿号/slash separated requirement strings."""
    if not text:
        return []
    if isinstance(text, (list, tuple)):
        return [compact(x) for x in text if compact(x)]
    parts = re.split(r"[,，、;；/|]+", str(text))
    return [compact(p) for p in parts if compact(p)]


# LOGGING_AND_COMMENTS_DECISIONS
# helper module: no logging by design (library code, stdout belongs to MCP frames);
# comments kept only for non-obvious parsing rules (salary units, date ambiguity).
