# -*- coding: utf-8 -*-
"""Job-search timeline: turn a start date into dated phases and a yearly rhythm.

The calendar is a coaching template. It never claims that a batch or exam date is
official: every milestone carries that caveat and the caller must verify against
the actual announcement.
"""
from __future__ import annotations

import datetime as _dt

from .profile import JOB_TYPE_LABELS
from .util import compact, data_dir, load_json

_TIMELINES = None


def timelines():
    global _TIMELINES
    if _TIMELINES is None:
        _TIMELINES = load_json(data_dir() / "timelines.json", {}) or {}
    return _TIMELINES


def types():
    return timelines().get("types") or {}


def _date(value, fallback):
    if not value:
        return fallback
    text = compact(value)[:10]
    try:
        return _dt.date.fromisoformat(text)
    except ValueError:
        raise ValueError("日期格式应为 YYYY-MM-DD：%s" % value)


def _calendar_for(job_type, start, months=6):
    rows = (timelines().get("annual_calendar") or {}).get(job_type) or []
    out = []
    for item in rows:
        try:
            month = int(item.get("month"))
        except (TypeError, ValueError):
            continue
        year = start.year if month >= start.month else start.year + 1
        distance = (year - start.year) * 12 + month - start.month
        if 0 <= distance <= months:
            out.append({"month": "%04d-%02d" % (year, month), "title": item.get("title", ""),
                        "distance_months": distance})
    out.sort(key=lambda x: x["month"])
    return out


def plan(job_type="experienced", start=None, weeks=None, deadline=None):
    """Build a dated plan. Returns dates, actions, gates and caveats."""
    info = types().get(job_type)
    if info is None:
        raise ValueError("未知求职类型：%s（可选：%s）" % (
            job_type, "、".join(sorted(types()))))
    start_date = _date(start, _dt.date.today())
    try:
        weeks = int(weeks or info.get("default_weeks") or 12)
    except (TypeError, ValueError):
        raise ValueError("weeks 必须是整数")
    if not 1 <= weeks <= 104:
        raise ValueError("weeks 应在 1-104 之间")

    phases = []
    for phase in info.get("phases") or []:
        offset = int(phase.get("offset_days") or 0)
        days = max(1, int(phase.get("days") or 1))
        phase_start = start_date + _dt.timedelta(days=offset)
        phase_end = phase_start + _dt.timedelta(days=days - 1)
        end_week = (phase_end - start_date).days / 7.0
        phases.append({
            "id": phase.get("id", ""),
            "title": phase.get("title", ""),
            "start": phase_start.isoformat(),
            "end": phase_end.isoformat(),
            "days": days,
            "goal": phase.get("goal", ""),
            "actions": list(phase.get("actions") or []),
            "gate": phase.get("gate", ""),
            "in_window": end_week <= weeks + 0.5,
        })

    warnings = ["模板只给节奏，不承诺任何批次、公告或截止日期；以官方公告和岗位页面为准。"]
    plan_end = start_date + _dt.timedelta(days=weeks * 7)
    deadline_date = None
    if deadline:
        deadline_date = _date(deadline, None)
        if deadline_date < start_date:
            raise ValueError("deadline 早于 start")
        weeks_left = round((deadline_date - start_date).days / 7.0, 1)
        if deadline_date < plan_end:
            warnings.append("距离截止仅 %.1f 周，默认节奏 %d 周：需要并行推进或压缩非关键阶段。"
                            % (weeks_left, weeks))
        else:
            warnings.append("距离截止 %.1f 周，默认节奏 %d 周，时间充足。"
                            % (weeks_left, weeks))

    overdue = [p["title"] for p in phases if not p["in_window"]]
    if overdue:
        warnings.append("以下阶段超出当前 %d 周窗口，可延长 weeks 或只做其中最关键的动作：%s"
                        % (weeks, "、".join(overdue)))

    result = {
        "job_type": job_type,
        "job_type_label": JOB_TYPE_LABELS.get(job_type, info.get("label", job_type)),
        "start": start_date.isoformat(),
        "end": plan_end.isoformat(),
        "weeks": weeks,
        "deadline": deadline_date.isoformat() if deadline_date else "",
        "phases": phases,
        "calendar": _calendar_for(job_type, start_date),
        "weekly_rhythm": list(timelines().get("weekly_rhythm") or []),
        "warnings": warnings,
        "notice": "节点由开始日推算，仅为行动节奏；报名、笔试与面试日期以官方公告为准。",
    }
    result["markdown"] = render(result)
    return result


def render(result):
    lines = ["## 求职时间线 · %s" % result.get("job_type_label", ""), ""]
    lines.append("- 开始：%s；节奏：%d 周（至 %s）" % (
        result.get("start"), result.get("weeks", 0), result.get("end")))
    if result.get("deadline"):
        lines.append("- 目标截止：%s" % result["deadline"])
    for warning in result.get("warnings") or []:
        lines.append("- 注意：%s" % warning)
    lines.append("")
    lines.append("### 阶段与门禁")
    lines.append("")
    lines.append("| 阶段 | 日期 | 目标 | 门禁 |")
    lines.append("| --- | --- | --- | --- |")
    for phase in result.get("phases") or []:
        flag = "" if phase.get("in_window") else "（超出窗口）"
        lines.append("| %s%s | %s ~ %s | %s | %s |" % (
            phase.get("title", "").replace("|", "/"), flag,
            phase.get("start"), phase.get("end"),
            (phase.get("goal") or "-").replace("|", "/"),
            (phase.get("gate") or "-").replace("|", "/")))
    lines.append("")
    for phase in result.get("phases") or []:
        lines.append("#### %s（%s ~ %s）" % (phase.get("title"), phase.get("start"),
                                            phase.get("end")))
        for action in phase.get("actions") or []:
            lines.append("- [ ] %s" % action)
        if phase.get("gate"):
            lines.append("> 门禁：%s" % phase["gate"])
        lines.append("")
    if result.get("calendar"):
        lines.append("### 近半年节点")
        lines.append("")
        for item in result["calendar"]:
            lines.append("- %s：%s" % (item.get("month"), item.get("title")))
        lines.append("")
    if result.get("weekly_rhythm"):
        lines.append("### 每周固定节奏")
        lines.append("")
        for item in result["weekly_rhythm"]:
            lines.append("- %s" % item)
        lines.append("")
    lines.append("> %s" % result.get("notice", ""))
    return "\n".join(lines).strip() + "\n"


# LOGGING_AND_COMMENTS_DECISIONS
# No logging: the module is called from a stdio MCP server. Dates are computed from
# the user's start date only, and every output repeats that official announcements
# override the template. Unknown job types fail loudly instead of silently falling
# back to a generic plan that would mislead a campus or public-sector candidate.
