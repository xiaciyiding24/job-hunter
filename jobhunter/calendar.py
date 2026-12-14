# -*- coding: utf-8 -*-
"""Calendar export: turn the application board into a local .ics file.

Events are all-day entries derived from the board's interview dates and next
actions. Nothing is sent anywhere; the file is written locally so the user can
import it into any calendar app. Reminders remain the user's own choice.
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

from .tracker import ACTIVE, CLOSED, STATUS_LABELS
from .util import compact, home_dir, now_iso, stable_id

_DATE_RE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")


def _event_date(value):
    match = _DATE_RE.search(compact(value))
    if not match:
        return None
    try:
        return _dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _escape(text):
    text = compact(text)
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _fold(line):
    """RFC 5545 line folding: max 75 octets per physical line."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, current, size = [], [], 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > 73:
            parts.append("".join(current))
            current, size = [], 0
        current.append(char)
        size += width
    if current:
        parts.append("".join(current))
    return "\r\n ".join(parts)


def _block(event):
    lines = [
        "BEGIN:VEVENT",
        "UID:%s" % event["uid"],
        "DTSTAMP:%s" % event["stamp"],
        "DTSTART;VALUE=DATE:%s" % event["date"].replace("-", ""),
        "SUMMARY:%s" % _escape(event["summary"]),
        "DESCRIPTION:%s" % _escape(event["description"]),
        "CATEGORIES:%s" % _escape(event["kind"]),
        "TRANSP:%s" % ("OPAQUE" if event["kind"] == "面试" else "TRANSPARENT"),
        "END:VEVENT",
    ]
    return "\r\n".join(_fold(line) for line in lines)


def _events(board, include_followups, include_interviews):
    events, seen = [], set()
    for app in board.get("applications") or []:
        company = compact(app.get("company")) or "未命名公司"
        title = compact(app.get("title")) or "未命名岗位"
        status = app.get("status", "saved")
        base_desc = []
        if app.get("location"):
            base_desc.append("地点：%s" % compact(app["location"]))
        if app.get("salary"):
            base_desc.append("薪资原文：%s" % compact(app["salary"]))
        base_desc.append("状态：%s" % STATUS_LABELS.get(status, status))
        if app.get("url"):
            base_desc.append("链接：%s" % compact(app["url"]))
        if app.get("notes"):
            base_desc.append("备注：%s" % compact(app["notes"]))

        if include_interviews and app.get("interview_at"):
            date = _event_date(app["interview_at"])
            if date:
                kind = "面试"
                uid = stable_id("interview", company, title, date.isoformat(),
                                length=20) + "@job-hunter"
                if uid not in seen:
                    seen.add(uid)
                    events.append({
                        "uid": uid, "kind": kind, "date": date.isoformat(),
                        "summary": "[面试] %s · %s" % (company, title),
                        "description": "\n".join(["面试时间：%s" % compact(app["interview_at"])]
                                                 + base_desc),
                    })
        if include_followups and status in ACTIVE and status not in CLOSED \
                and app.get("next_action_at"):
            date = _event_date(app["next_action_at"])
            if date:
                action = compact(app.get("next_action")) or "跟进"
                uid = stable_id("followup", company, title, date.isoformat(),
                                action, length=20) + "@job-hunter"
                if uid not in seen:
                    seen.add(uid)
                    events.append({
                        "uid": uid, "kind": "跟进", "date": date.isoformat(),
                        "summary": "[跟进] %s · %s" % (company, title),
                        "description": "\n".join(["待办：%s" % action] + base_desc),
                    })
    events.sort(key=lambda e: (e["date"], e["kind"], e["summary"]))
    return events


def build_calendar(board, path=None, include_followups=True, include_interviews=True,
                   now=None):
    """Write an .ics calendar for the board and return a summary."""
    board = board or {"applications": []}
    stamp = (now or _dt.datetime.now(_dt.timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    events = _events(board, include_followups, include_interviews)
    for event in events:
        event["stamp"] = stamp
    body = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//job-hunter//application calendar//ZH",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:求职跟进",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ]
    body.extend(_block(event) for event in events)
    body.append("END:VCALENDAR")
    content = "\r\n".join(body) + "\r\n"

    target = Path(path).expanduser() if path else home_dir() / "job-hunter.ics"
    target.parent.mkdir(parents=True, exist_ok=True)
    # Binary write: text mode would translate the CRLF line endings again on Windows.
    target.write_bytes(content.encode("utf-8"))
    return {
        "path": str(target),
        "events": len(events),
        "interviews": sum(1 for e in events if e["kind"] == "面试"),
        "followups": sum(1 for e in events if e["kind"] == "跟进"),
        "generated_at": now_iso(),
        "content": content,
        "markdown": _render(events, target),
        "notice": "日历只写入本地文件，不自动创建提醒；导入后请自行确认时区与提醒时间。",
    }


def _render(events, target):
    lines = ["## 日历导出", "", "- 文件：%s" % target, "- 事件：%d 条" % len(events), ""]
    if not events:
        lines.append("看板中没有可导出的面试或跟进日期。")
        return "\n".join(lines).strip() + "\n"
    lines.append("| 日期 | 类型 | 事件 |")
    lines.append("| --- | --- | --- |")
    for event in events:
        lines.append("| %s | %s | %s |" % (event["date"], event["kind"],
                                          event["summary"].replace("|", "/")))
    lines.append("")
    lines.append("> 导入 .ics 后，面试与跟进会显示为全天事件，不会自动发送任何通知。")
    return "\n".join(lines).strip() + "\n"


# LOGGING_AND_COMMENTS_DECISIONS
# No logging and no network: the .ics file stays on disk. All-day events are used
# because the board stores dates, not time zones; inventing a time would create
# wrong reminders. Lines are folded by UTF-8 octets so Chinese summaries remain
# valid RFC 5545 content instead of being truncated by a byte-unaware split.
