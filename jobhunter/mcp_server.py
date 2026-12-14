# -*- coding: utf-8 -*-
"""Minimal stdio MCP server (newline-delimited JSON-RPC 2.0).

stdout carries protocol frames only; all diagnostics go to stderr.
"""
from __future__ import annotations

import json
import sys
import traceback

from . import __version__
from .calendar import build_calendar
from .company import assess, checklist
from .forms import build_fill_plan, render_plan, verify_report
from .interview import (debrief, follow_up_text, render_pack, salary_plan,
                        select_questions, star_skeleton)
from .jd import parse_job
from .matching import rank
from .models import JobPosting
from .offer import compare as offer_compare
from .timeline import plan as timeline_plan
from .profile import (completeness, load_profile, merge_profile, normalize_profile,
                      sample_profile, save_profile, summary, validate_profile)
from .report import full_briefing, job_detail, job_table, profile_snapshot
from .resume import ats_check, build_resume, cover_letter, render_markdown
from .search import build_search_plan, render_search_plan
from .tracker import (add_application, load_board, render_board, save_board,
                      set_interview, stats, update_status)
from .util import home_dir, load_json, save_json, today_iso

SERVER_NAME = "jobhunter"
SERVER_VERSION = __version__

TOOLS = [
    {
        "name": "profile_get",
        "description": "读取求职档案（路径或默认 ~/.job_hunter/profile.json），返回档案与完整度。",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string", "description": "档案路径，可省略"},
            "redact": {"type": "boolean", "description": "是否脱敏身份证/住址等"},
        }},
    },
    {
        "name": "profile_update",
        "description": "以深合并方式更新档案；列表字段会被整体替换。写盘前做格式校验。",
        "inputSchema": {"type": "object", "properties": {
            "patch": {"type": "object"},
            "path": {"type": "string"},
        }, "required": ["patch"]},
    },
    {
        "name": "profile_validate",
        "description": "校验档案完整性、联系方式、时间线与薪资区间，返回错误/提醒/待补项。",
        "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}},
    },
    {
        "name": "search_plan",
        "description": "生成岗位检索式、平台入口与执行纪律；不执行搜索、不虚构岗位。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"], "description": "档案对象或路径"},
            "job_type": {"type": "string", "enum": ["campus", "experienced", "intern",
                                                    "public_sector", "part_time", "freelance"]},
            "max_queries": {"type": "integer", "default": 14},
        }},
    },
    {
        "name": "timeline_plan",
        "description": "按校招/社招/实习/体制内等类型生成带日期的阶段计划与每周节奏；模板不替代官方公告。",
        "inputSchema": {"type": "object", "properties": {
            "job_type": {"type": "string", "enum": ["campus", "experienced", "intern",
                                                   "public_sector", "part_time", "freelance"]},
            "start": {"type": "string", "description": "开始日期 YYYY-MM-DD，默认今天"},
            "weeks": {"type": "integer", "description": "规划周数，默认按类型"},
            "deadline": {"type": "string", "description": "目标截止日期 YYYY-MM-DD"},
        }},
    },
    {
        "name": "parse_jd",
        "description": "解析一条 JD 文本为结构化岗位（技能/学历/年限/薪资/风险信号）。",
        "inputSchema": {"type": "object", "properties": {
            "text": {"type": "string"},
            "meta": {"type": "object", "description": "title/company/location/url 等覆盖项"},
        }, "required": ["text"]},
    },
    {
        "name": "match_jobs",
        "description": "按档案对岗位列表打分排序，返回档位、硬伤、差距与可解释的评分拆解。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"]},
            "jobs": {"type": "array", "items": {"type": ["object", "string"]}},
            "limit": {"type": "integer", "default": 20},
            "markdown": {"type": "boolean", "default": True},
        }, "required": ["jobs"]},
    },
    {
        "name": "company_checklist",
        "description": "按公司类型生成背调核查清单、核查入口与面试必问。",
        "inputSchema": {"type": "object", "properties": {
            "company": {"type": "string"},
            "company_type": {"type": "string", "description": "foreign/private/soe/joint_venture/public_institution/government/ngo/startup/unknown"},
        }, "required": ["company"]},
    },
    {
        "name": "company_assess",
        "description": "基于用户提供的证据评估雇主风险（A–E），未检出≠安全，证据不足会明确标注。",
        "inputSchema": {"type": "object", "properties": {
            "evidence": {"type": "object", "description": "company/company_type/facts/signals/reviews/sources/notes"},
        }, "required": ["evidence"]},
    },
    {
        "name": "resume_build",
        "description": "按目标岗位生成定制简历（Markdown/HTML）、差距与 ATS 自检；不虚构经历。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"]},
            "job": {"type": ["object", "string"], "description": "岗位对象、JD 文本或路径"},
            "lang": {"type": "string", "enum": ["zh", "en"], "default": "zh"},
            "style": {"type": "string", "enum": ["professional", "concise"], "default": "professional"},
            "include_cover_letter": {"type": "boolean", "default": False},
            "include_html": {"type": "boolean", "default": False},
            "ats": {"type": "boolean", "default": True},
        }, "required": ["job"]},
    },
    {
        "name": "web_form_plan",
        "description": "生成网申填写计划。敏感字段默认留空；最终提交必须由用户本人点击。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"]},
            "fields": {"type": "array", "items": {"type": "object"},
                       "description": "[{label,name,id,type,options,required,selector}]"},
            "url": {"type": "string"},
            "consent": {"type": "array", "items": {"type": "string"},
                        "description": "用户逐项同意的敏感字段 key"},
            "job": {"type": ["object", "string"]},
        }, "required": ["fields"]},
    },
    {
        "name": "web_form_verify",
        "description": "把页面回读值与填写计划逐项比对，报告被改写或未填上的字段。",
        "inputSchema": {"type": "object", "properties": {
            "plan": {"type": "object"},
            "observed": {"type": "object", "description": "selector -> 页面实际值"},
        }, "required": ["plan", "observed"]},
    },
    {
        "name": "tracker_add",
        "description": "把岗位加入投递看板，自动生成下一步跟进日期。",
        "inputSchema": {"type": "object", "properties": {
            "job": {"type": ["object", "string"]},
            "status": {"type": "string", "default": "saved"},
            "notes": {"type": "string"},
            "resume_path": {"type": "string"},
            "board": {"type": "string"},
        }, "required": ["job"]},
    },
    {
        "name": "tracker_update",
        "description": "更新投递状态（已投/面试/offer/拒绝等），记录历史与下一步。",
        "inputSchema": {"type": "object", "properties": {
            "app_id": {"type": "string"},
            "status": {"type": "string"},
            "note": {"type": "string"},
            "when": {"type": "string"},
            "interview_at": {"type": "string", "description": "安排面试时传 ISO 时间"},
            "board": {"type": "string"},
        }, "required": ["app_id", "status"]},
    },
    {
        "name": "tracker_list",
        "description": "查看投递看板、今日到期跟进与漏斗统计。",
        "inputSchema": {"type": "object", "properties": {
            "board": {"type": "string"},
            "active_only": {"type": "boolean", "default": False},
        }},
    },
    {
        "name": "calendar_export",
        "description": "把投递看板的面试与跟进待办导出为本地 .ics 日历；不创建提醒、不发送任何内容。",
        "inputSchema": {"type": "object", "properties": {
            "board": {"type": ["string", "object"]},
            "path": {"type": "string", "description": "导出路径，默认 ~/.job_hunter/job-hunter.ics"},
            "include_followups": {"type": "boolean", "default": True},
            "include_interviews": {"type": "boolean", "default": True},
        }},
    },
    {
        "name": "interview_pack",
        "description": "按岗位族与轮次生成面试题包、回答骨架、追问、反问清单与 STAR 素材。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"]},
            "job": {"type": ["object", "string"]},
            "stage": {"type": "string", "description": "hr/business/technical/case/group/public/final"},
            "limit": {"type": "integer", "default": 18},
        }},
    },
    {
        "name": "salary_plan",
        "description": "生成谈薪区间、脚本与要问清的条款；所有数字来自用户档案。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"]},
            "job": {"type": ["object", "string"]},
            "offer": {"type": "object", "description": "{annual, base, bonus, ...}"},
        }},
    },
    {
        "name": "offer_compare",
        "description": "比较多个 offer 的总包、现金占比与自评维度；缺项不计分并报告覆盖率，不做市场行情推测。",
        "inputSchema": {"type": "object", "properties": {
            "offers": {"type": "array", "items": {"type": "object"},
                       "description": "[{company,title,base_monthly,months,bonus_months,sign_on,equity_annual,ratings{}}]"},
            "profile": {"type": ["object", "string"]},
            "weights": {"type": "object", "description": "覆盖 rubric 权重，如 {total:30,cash:10}"},
        }, "required": ["offers"]},
    },
    {
        "name": "followup_text",
        "description": "生成感谢信/进度跟进/接受或婉拒 offer 的邮件文本，缺口以 [待补充] 标注。",
        "inputSchema": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["thank_you", "no_response", "offer_accept", "offer_decline"]},
            "context": {"type": "object"},
        }, "required": ["kind"]},
    },
    {
        "name": "debrief",
        "description": "把面试后的原始记录转成风险提示、复盘清单与下一步行动。",
        "inputSchema": {"type": "object", "properties": {
            "notes": {"type": "string"},
        }, "required": ["notes"]},
    },
    {
        "name": "report",
        "description": "生成完整求职简报（档案、岗位筛选、本周行动、投递看板）。",
        "inputSchema": {"type": "object", "properties": {
            "profile": {"type": ["object", "string"]},
            "jobs": {"type": "array", "items": {"type": ["object", "string"]}},
            "include_board": {"type": "boolean", "default": True},
            "board": {"type": "string"},
        }},
    },
    {
        "name": "demo_profile",
        "description": "返回虚构演示档案，用于试跑流程；不得当作真实候选人数据。",
        "inputSchema": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["experienced", "campus"], "default": "experienced"},
        }},
    },
]


def _profile(args):
    value = args.get("profile")
    if isinstance(value, dict):
        return normalize_profile(value)
    if isinstance(value, str) and value.strip():
        return load_profile(value.strip())
    return load_profile(home_dir() / "profile.json")


def _job(value):
    if isinstance(value, dict):
        if value.get("raw_text") and not value.get("title"):
            return parse_job(value["raw_text"], value)
        return JobPosting.from_dict(value)
    if isinstance(value, str):
        text = value.strip()
        if text.lower().endswith(".json"):
            data = load_json(text, None)
            if data is None:
                raise ValueError("无法读取岗位文件：%s" % text)
            if isinstance(data, dict) and data.get("jobs"):
                data = data["jobs"][0]
            return _job(data[0] if isinstance(data, list) else data)
        return parse_job(text)
    raise ValueError("job 需要对象或文本")


def _board(args):
    value = args.get("board")
    if isinstance(value, dict):
        return value
    return load_board(value or None)


def tool_profile_get(args):
    profile = _profile(args)
    percent, missing = completeness(profile)
    return {"profile": profile, "completeness": percent, "missing": missing,
            "summary": summary(profile), "markdown": profile_snapshot(profile)}


def tool_profile_update(args):
    path = args.get("path") or str(home_dir() / "profile.json")
    base = load_profile(path)
    merged = merge_profile(base, args.get("patch") or {})
    save_profile(path, merged)
    return {"path": path, "completeness": completeness(merged)[0],
            "validation": validate_profile(merged)}


def tool_profile_validate(args):
    profile = _profile(args)
    percent, missing = completeness(profile)
    return dict(validate_profile(profile), completeness=percent, missing=missing)


def tool_search_plan(args):
    profile = _profile(args)
    plan = build_search_plan(profile, args.get("job_type"), int(args.get("max_queries") or 14))
    plan["markdown"] = render_search_plan(plan)
    return plan


def tool_timeline_plan(args):
    return timeline_plan(args.get("job_type") or "experienced", args.get("start") or None,
                         args.get("weeks") or None, args.get("deadline") or None)


def tool_parse_jd(args):
    job = parse_job(args.get("text") or "", args.get("meta") or {})
    return job.to_dict()


def tool_match_jobs(args):
    profile = _profile(args)
    jobs = [_job(x) for x in args.get("jobs") or []]
    results = rank(profile, jobs)
    limit = int(args.get("limit") or 20)
    out = {"total": len(results), "results": results[:limit]}
    if args.get("markdown", True):
        out["markdown"] = job_table(results, limit)
        out["top_detail"] = job_detail(results[0], jobs[0]) if results else ""
    return out


def tool_company_checklist(args):
    data = checklist(args.get("company_type") or "", args.get("company") or "")
    return data


def tool_company_assess(args):
    return assess(args.get("evidence") or {})


def tool_resume_build(args):
    profile = _profile(args)
    job = _job(args.get("job"))
    lang = args.get("lang") or "zh"
    resume = build_resume(profile, job, lang=lang, style=args.get("style") or "professional")
    markdown = render_markdown(resume)
    out = {"resume": resume, "markdown": markdown}
    if args.get("ats", True):
        out["ats"] = ats_check(markdown, job, profile)
    if args.get("include_cover_letter"):
        out["cover_letter"] = cover_letter(profile, job, lang)
    if args.get("include_html"):
        from .resume import render_html
        out["html"] = render_html(resume)
    return out


def tool_web_form_plan(args):
    profile = _profile(args)
    job = _job(args["job"]).to_dict() if args.get("job") else None
    plan = build_fill_plan(profile, args.get("fields") or [], consent=args.get("consent") or [],
                           job=job, url=args.get("url") or "")
    plan["markdown"] = render_plan(plan)
    return plan


def tool_web_form_verify(args):
    return verify_report(args.get("plan") or {}, args.get("observed") or {})


def tool_tracker_add(args):
    board = _board(args)
    job = _job(args.get("job")).to_dict()
    app = add_application(board, job, status=args.get("status") or "saved",
                          notes=args.get("notes") or "",
                          resume_path=args.get("resume_path") or "")
    save_board(board, args.get("board") or None)
    return {"application": app, "board_size": len(board["applications"])}


def tool_tracker_update(args):
    board = _board(args)
    app_id = args.get("app_id")
    status = args.get("status")
    if args.get("interview_at"):
        app = set_interview(board, app_id, args["interview_at"], note=args.get("note") or "")
    else:
        app = update_status(board, app_id, status, note=args.get("note") or "",
                            when=args.get("when") or None)
    save_board(board, args.get("board") or None)
    return {"application": app, "stats": stats(board)}


def tool_tracker_list(args):
    board = _board(args)
    return {"markdown": render_board(board, only_active=bool(args.get("active_only"))),
            "stats": stats(board), "board": board}


def tool_calendar_export(args):
    board = _board(args)
    return build_calendar(board, args.get("path") or None,
                          include_followups=args.get("include_followups", True),
                          include_interviews=args.get("include_interviews", True))


def tool_interview_pack(args):
    profile = _profile(args)
    job = _job(args["job"]).to_dict() if args.get("job") else None
    pack = select_questions(profile, job, args.get("stage"), int(args.get("limit") or 18))
    pack["markdown"] = render_pack(pack, profile, job)
    pack["star"] = star_skeleton(profile, job)
    return pack


def tool_salary_plan(args):
    profile = _profile(args)
    job = _job(args["job"]).to_dict() if args.get("job") else None
    return salary_plan(profile, job, args.get("offer") or {})


def tool_offer_compare(args):
    profile = _profile(args) if args.get("profile") else None
    return offer_compare(args.get("offers") or [], profile, args.get("weights") or {})


def tool_followup_text(args):
    return {"text": follow_up_text(args.get("kind") or "thank_you", args.get("context") or {})}


def tool_debrief(args):
    return debrief(args.get("notes") or "")


def tool_report(args):
    profile = _profile(args)
    ranked = None
    if args.get("jobs"):
        ranked = rank(profile, [_job(x) for x in args["jobs"]])
    board = _board(args) if args.get("include_board", True) else None
    return {"markdown": full_briefing(profile, ranked, board), "today": today_iso()}


def tool_demo_profile(args):
    return {"profile": sample_profile(args.get("kind") or "experienced"),
            "notice": "虚构演示数据，仅用于试跑工作流。"}


HANDLERS = {
    "profile_get": tool_profile_get,
    "profile_update": tool_profile_update,
    "profile_validate": tool_profile_validate,
    "search_plan": tool_search_plan,
    "timeline_plan": tool_timeline_plan,
    "parse_jd": tool_parse_jd,
    "match_jobs": tool_match_jobs,
    "company_checklist": tool_company_checklist,
    "company_assess": tool_company_assess,
    "resume_build": tool_resume_build,
    "web_form_plan": tool_web_form_plan,
    "web_form_verify": tool_web_form_verify,
    "tracker_add": tool_tracker_add,
    "tracker_update": tool_tracker_update,
    "tracker_list": tool_tracker_list,
    "calendar_export": tool_calendar_export,
    "interview_pack": tool_interview_pack,
    "salary_plan": tool_salary_plan,
    "offer_compare": tool_offer_compare,
    "followup_text": tool_followup_text,
    "debrief": tool_debrief,
    "report": tool_report,
    "demo_profile": tool_demo_profile,
}


def _response(req_id, result=None, error=None):
    frame = {"jsonrpc": "2.0", "id": req_id}
    if error is not None:
        frame["error"] = error
    else:
        frame["result"] = result
    return frame


def handle_request(req):
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}
    if method == "initialize":
        return _response(req_id, {
            "protocolVersion": params.get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return _response(req_id, {})
    if method == "tools/list":
        return _response(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            return _response(req_id, error={"code": -32601, "message": "未知工具：%s" % name})
        try:
            result = handler(arguments)
            return _response(req_id, {"content": [
                {"type": "text", "text": json.dumps(result, ensure_ascii=False)}]})
        except Exception as exc:  # surface as tool error, keep the stream alive
            print("[jobhunter] tool %s failed: %s" % (name, exc), file=sys.stderr)
            return _response(req_id, {"content": [
                {"type": "text", "text": json.dumps({"ok": False, "error": str(exc)},
                                                    ensure_ascii=False)}],
                "isError": True})
    return _response(req_id, error={"code": -32601, "message": "未知方法：%s" % method})


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    print("[jobhunter] MCP server v%s 启动（stdio）" % SERVER_VERSION, file=sys.stderr)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            stdout.write(json.dumps(_response(None, error={"code": -32700, "message": str(exc)})) + "\n")
            stdout.flush()
            continue
        if isinstance(req, list):
            responses = [r for r in (handle_request(x) for x in req) if r]
            if responses:
                stdout.write(json.dumps(responses, ensure_ascii=False) + "\n")
        else:
            response = handle_request(req)
            if response:
                stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        stdout.flush()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        serve()
    except KeyboardInterrupt:
        return 0
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# stdio frames are the only stdout output; logs go to stderr so a host cannot
# mis-parse them as JSON-RPC. Tool errors are returned as isError results rather
# than killing the process, because a single bad argument should not drop the whole
# session. No file writes happen except through explicit profile/tracker tools.
