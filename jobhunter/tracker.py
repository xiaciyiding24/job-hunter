# -*- coding: utf-8 -*-
"""Application tracker: a local JSON board with statuses, follow-ups and stats."""
from __future__ import annotations

import csv
import datetime as _dt

from .util import (add_days, compact, days_between, home_dir, load_json, now_iso,
                   save_json, stable_id, today_iso)

STATUSES = ["saved", "preparing", "applied", "screening", "interview",
            "offer", "rejected", "withdrawn", "archived"]
STATUS_LABELS = {
    "saved": "已收藏", "preparing": "准备中", "applied": "已投递",
    "screening": "筛选中", "interview": "面试中", "offer": "已发 offer",
    "rejected": "已拒/未通过", "withdrawn": "已撤回", "archived": "已归档",
}
ACTIVE = {"saved", "preparing", "applied", "screening", "interview", "offer"}
CLOSED = {"rejected", "withdrawn", "archived"}

# Days until the next nudge, counted from the moment the status was set.
NEXT_ACTION = {
    "saved": (1, "补齐简历并决定是否投递"),
    "preparing": (1, "完成定制简历与网申准备"),
    "applied": (3, "确认简历已被查看；准备跟进话术"),
    "screening": (2, "准备 HR 电话与岗位问题"),
    "interview": (1, "复盘本轮面试并发送感谢信"),
    "offer": (1, "核对 offer 条款并准备谈薪"),
}


def board_path(explicit=None):
    return explicit or (home_dir() / "applications.json")


def empty_board():
    return {"version": 1, "updated_at": now_iso(), "applications": []}


def load_board(path=None):
    data = load_json(board_path(path), None)
    if not isinstance(data, dict):
        return empty_board()
    data.setdefault("version", 1)
    data.setdefault("applications", [])
    if not isinstance(data["applications"], list):
        data["applications"] = []
    return data


def save_board(board, path=None):
    board["updated_at"] = now_iso()
    return save_json(board_path(path), board)


def _from_job(job):
    job = job or {}
    return {
        "job_id": compact(job.get("id")),
        "title": compact(job.get("title")),
        "company": compact(job.get("company")),
        "location": compact(job.get("location")),
        "salary": compact(job.get("salary_text")),
        "url": compact(job.get("url")),
        "source": compact(job.get("source")),
        "company_type": compact(job.get("company_type")),
    }


def add_application(board, job, status="saved", notes="", resume_path="", next_action=None):
    if status not in STATUSES:
        raise ValueError("未知状态：%s" % status)
    base = _from_job(job)
    if not base["title"] and not base["company"]:
        raise ValueError("至少需要岗位名称或公司名称")
    app_id = stable_id(base["company"], base["title"], base["job_id"] or base["url"])
    for app in board["applications"]:
        if app.get("id") == app_id:
            raise ValueError("该岗位已在看板中：%s" % app_id)
    days, default_action = NEXT_ACTION.get(status, (3, ""))
    today = today_iso()
    record = dict(base, id=app_id, status=status, notes=compact(notes),
                  resume_path=compact(resume_path), created_at=now_iso(),
                  updated_at=now_iso(), applied_at=today if status == "applied" else "",
                  next_action_at=add_days(today, days),
                  next_action=compact(next_action) or default_action,
                  interview_at="", contacts=[], feedback="", history=[
                      {"at": now_iso(), "status": status, "note": compact(notes) or "创建"}])
    board["applications"].append(record)
    return record


def find(board, app_id):
    for app in board.get("applications") or []:
        if app.get("id") == app_id:
            return app
    return None


def update_status(board, app_id, status, note="", when=None, next_action=""):
    if status not in STATUSES:
        raise ValueError("未知状态：%s" % status)
    app = find(board, app_id)
    if app is None:
        raise KeyError("未找到投递记录：%s" % app_id)
    when = when or today_iso()
    app["status"] = status
    app["updated_at"] = now_iso()
    if status == "applied" and not app.get("applied_at"):
        app["applied_at"] = when
    days, default_action = NEXT_ACTION.get(status, (0, ""))
    if status in CLOSED:
        app["next_action_at"] = ""
        app["next_action"] = ""
    else:
        app["next_action_at"] = add_days(when, days) if days else ""
        app["next_action"] = compact(next_action) or default_action
    app.setdefault("history", []).append({"at": now_iso(), "status": status,
                                          "note": compact(note)})
    return app


def set_interview(board, app_id, when_iso, note=""):
    app = find(board, app_id)
    if app is None:
        raise KeyError("未找到投递记录：%s" % app_id)
    app["interview_at"] = compact(when_iso)
    app["status"] = "interview"
    app["updated_at"] = now_iso()
    app["next_action_at"] = add_days(when_iso[:10], 1)
    app["next_action"] = "面试复盘并发送感谢信"
    app.setdefault("history", []).append({"at": now_iso(), "status": "interview",
                                          "note": compact(note) or "安排面试 %s" % when_iso})
    return app


def due(board, today=None):
    """Applications whose next action is due, with overdue days."""
    today = today or today_iso()
    rows = []
    for app in board.get("applications") or []:
        when = app.get("next_action_at") or ""
        if not when or app.get("status") in CLOSED:
            continue
        try:
            overdue = days_between(when, today)
        except ValueError:
            continue
        if overdue >= 0:
            rows.append(dict(app, overdue_days=overdue))
    rows.sort(key=lambda x: (-x["overdue_days"], x.get("company", "")))
    return rows


def stale(board, days=7, today=None):
    """Applied but silent for more than N days."""
    today = today or today_iso()
    out = []
    for app in board.get("applications") or []:
        if app.get("status") not in ("applied", "screening"):
            continue
        start = app.get("applied_at") or (app.get("created_at") or "")[:10]
        try:
            silent = days_between(start, today)
        except ValueError:
            continue
        if silent >= days:
            out.append(dict(app, silent_days=silent))
    out.sort(key=lambda x: -x["silent_days"])
    return out


def stats(board):
    apps = board.get("applications") or []
    by_status = {status: 0 for status in STATUSES}
    for app in apps:
        by_status[app.get("status", "saved")] = by_status.get(app.get("status", "saved"), 0) + 1
    applied = sum(by_status[s] for s in ("applied", "screening", "interview", "offer", "rejected"))
    interviews = by_status["interview"] + by_status["offer"]
    offers = by_status["offer"]
    response = interviews + by_status["rejected"]
    return {
        "total": len(apps),
        "active": sum(by_status[s] for s in ACTIVE),
        "by_status": by_status,
        "applied": applied,
        "interviews": interviews,
        "offers": offers,
        "interview_rate": round(interviews / applied * 100, 1) if applied else 0.0,
        "response_rate": round(response / applied * 100, 1) if applied else 0.0,
        "offer_rate": round(offers / applied * 100, 1) if applied else 0.0,
        "labels": STATUS_LABELS,
    }


def render_board(board, only_active=False):
    apps = board.get("applications") or []
    if only_active:
        apps = [a for a in apps if a.get("status") in ACTIVE]
    lines = ["## 投递看板", ""]
    s = stats(board)
    lines.append("- 总数 %d / 在途 %d / 面试 %d / offer %d / 面试率 %.1f%%" % (
        s["total"], s["active"], s["interviews"], s["offers"], s["interview_rate"]))
    lines.append("")
    if not apps:
        lines.append("暂无记录。")
        return "\n".join(lines) + "\n"
    lines.append("| 状态 | 公司 | 岗位 | 地点 | 投递日 | 下一步 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for app in apps:
        nxt = app.get("next_action") or ""
        if app.get("next_action_at"):
            nxt = "%s（%s）" % (nxt, app["next_action_at"])
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            STATUS_LABELS.get(app.get("status"), app.get("status")),
            (app.get("company") or "").replace("|", "/"),
            (app.get("title") or "").replace("|", "/"),
            (app.get("location") or "").replace("|", "/"),
            app.get("applied_at") or "-",
            nxt.replace("|", "/") or "-"))
    lines.append("")
    return "\n".join(lines)


def render_due(board, today=None):
    rows = due(board, today)
    if not rows:
        return "没有到期的跟进动作。\n"
    lines = ["## 今日跟进", ""]
    for app in rows:
        flag = "（逾期 %d 天）" % app["overdue_days"] if app["overdue_days"] else ""
        lines.append("- **%s · %s** %s：%s" % (app.get("company", ""), app.get("title", ""),
                                             flag, app.get("next_action", "推进")))
    return "\n".join(lines) + "\n"


def export_csv(board, path):
    cols = ["id", "company", "title", "location", "salary", "status", "applied_at",
            "next_action_at", "next_action", "url", "notes"]
    target = str(path)
    with open(target, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        for app in board.get("applications") or []:
            row = dict(app)
            row["status"] = STATUS_LABELS.get(app.get("status"), app.get("status"))
            writer.writerow(row)
    return target


def demo_board():
    board = empty_board()
    samples = [
        ({"title": "高级产品经理", "company": "示例科技（上海）", "location": "上海",
          "salary_text": "25-35K·14薪", "company_type": "private", "source": "示例"},
         "applied", "2026-11-03", "等待 HR 反馈"),
        ({"title": "数据分析师", "company": "示例外资企业", "location": "杭州",
          "salary_text": "20-28K", "company_type": "foreign", "source": "示例"},
         "interview", "2026-11-06", "二面准备"),
    ]
    for job, status, applied, note in samples:
        app = add_application(board, job, status="saved", notes=note)
        app["applied_at"] = applied
        app["status"] = status
        app["next_action_at"] = add_days(applied, 2)
        app.setdefault("history", []).append({"at": now_iso(), "status": status, "note": "演示"})
    return board


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. The board is a single JSON file so the user can inspect, back up and
# delete it easily. CSV is exported with utf-8-sig because Excel on Windows
# otherwise shows Chinese headers as mojibake. Status transitions are not strictly
# enforced: real job hunts move backwards (e.g. re-opened role) and blocking that
# would only push users to edit the file by hand.
