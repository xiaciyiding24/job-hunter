# -*- coding: utf-8 -*-
"""Command-line interface: profile, search, match, resume, forms, tracker, interview."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .calendar import build_calendar
from .company import assess, checklist, render_assessment, render_checklist
from .forms import build_fill_plan, render_plan, verify_report
from .interview import (debrief, follow_up_text, render_pack, salary_plan,
                        select_questions, star_skeleton)
from .jd import load_jobs, parse_job
from .offer import compare as offer_compare
from .timeline import plan as timeline_plan
from .matching import rank
from .profile import (completeness, load_profile, merge_profile, normalize_profile,
                      sample_profile, save_profile, summary, validate_profile)
from .report import (company_brief, delivery_checklist, full_briefing, job_detail,
                     job_table, profile_snapshot, weekly_plan, write_report)
from .resume import ats_check, build_resume, cover_letter, render_html, render_markdown
from .search import build_search_plan, channel_checklist, render_search_plan
from .tracker import (add_application, due, export_csv, load_board, render_board,
                      render_due, save_board, set_interview, stats, update_status)
from .util import home_dir, load_json, read_text, save_json, today_iso, write_text


def _profile_path(args):
    return Path(args.profile) if getattr(args, "profile", None) else home_dir() / "profile.json"


def _board_path(args):
    return Path(args.board) if getattr(args, "board", None) else home_dir() / "applications.json"


def _emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _write_out(path, content):
    if not path:
        return ""
    target = write_text(path, content)
    return str(target)


def _pick_job(jobs, args):
    if not jobs:
        raise SystemExit("岗位列表为空")
    if getattr(args, "job_id", ""):
        for job in jobs:
            if job.id == args.job_id:
                return job
        raise SystemExit("未找到岗位 id：%s" % args.job_id)
    idx = getattr(args, "job_index", 1) or 1
    if idx < 1 or idx > len(jobs):
        raise SystemExit("job-index 超出范围：1-%d" % len(jobs))
    return jobs[idx - 1]


def _jobs_from_args(args):
    if getattr(args, "jobs", ""):
        return load_jobs(args.jobs)
    if getattr(args, "jd", ""):
        return [parse_job(args.jd)]
    raise SystemExit("需要 --jobs 文件或 --jd 文本")


def cmd_init(args):
    target = _profile_path(args)
    if target.exists() and not args.force:
        raise SystemExit("档案已存在：%s（用 --force 覆盖）" % target)
    profile = sample_profile(args.kind) if args.demo else normalize_profile({})
    save_profile(target, profile)
    print("已创建档案：%s" % target)
    if args.demo:
        print("已填入演示数据（虚构人物），请逐项替换为你的真实信息。")


def cmd_profile(args):
    path = _profile_path(args)
    if args.action == "show":
        profile = load_profile(path)
        if not path.exists():
            raise SystemExit("档案不存在：%s 先运行 init" % path)
        if args.json:
            _emit(profile)
        else:
            print(profile_snapshot(profile), end="")
    elif args.action == "validate":
        profile = load_profile(path)
        result = validate_profile(profile)
        percent, missing = completeness(profile)
        result["completeness"] = percent
        result["missing"] = missing
        if args.json:
            _emit(result)
        else:
            print("完整度：%d%%" % percent)
            for e in result["errors"]:
                print("错误：%s" % e)
            for w in result["warnings"]:
                print("提醒：%s" % w)
            for m in missing:
                print("待补：%s" % m)
    elif args.action == "update":
        if not args.patch:
            raise SystemExit("需要 --patch patch.json")
        base = load_profile(path)
        patch = load_json(args.patch, {})
        merged = merge_profile(base, patch)
        save_profile(path, merged)
        print("已合并：%s（完整度 %d%%）" % (path, completeness(merged)[0]))
    elif args.action == "summary":
        profile = load_profile(path)
        _emit(summary(profile))


def cmd_search(args):
    profile = load_profile(_profile_path(args))
    plan = build_search_plan(profile, args.type, args.max_queries)
    if args.json:
        _emit(plan)
    else:
        print(render_search_plan(plan), end="")
    if args.channels:
        print("\n## 渠道清单\n")
        for item in channel_checklist(args.type or profile["job_search"].get("type")):
            print("- %s" % item)


def cmd_parse_jd(args):
    meta = load_json(args.meta, {}) if args.meta else {}
    text = args.text or (read_text(args.file) if args.file else "")
    job = parse_job(text, meta)
    if args.out:
        save_json(args.out, job.to_dict())
        print("已保存：%s" % args.out)
    if args.json:
        _emit(job.to_dict())
    else:
        print("%s · %s（%s）" % (job.company or "公司未识别", job.title or "岗位未识别",
                                job.location or "地点未识别"))
        print("技能：%s" % ("、".join(job.skills_required) or "未识别"))
        print("风险：%s" % ("、".join(f["label"] for f in job.red_flags) or "无"))
        print("提醒：%s" % ("、".join(w["label"] for w in job.warnings) or "无"))


def cmd_match(args):
    profile = load_profile(_profile_path(args))
    jobs = load_jobs(args.jobs)
    results = rank(profile, jobs)
    if args.out:
        save_json(args.out, {"generated": today_iso(), "results": results})
        print("已保存：%s" % args.out)
    if args.json:
        _emit(results[: args.limit] if args.limit else results)
    else:
        print(job_table(results, args.limit or 15), end="")
        if args.detail:
            for r in results[:3]:
                job = next((j for j in jobs if j.id == r["job_id"]), None)
                print(job_detail(r, job), end="")


def cmd_company(args):
    if args.action == "checklist":
        data = checklist(args.type, args.company)
        data["source_links"] = data.get("source_links") or []
        if args.json:
            _emit(data)
        else:
            print(render_checklist(data), end="")
    else:
        evidence = load_json(args.evidence, None) if args.evidence else None
        if evidence is None:
            raise SystemExit("assess 需要 --evidence evidence.json")
        if args.company:
            evidence["company"] = args.company
        if args.type:
            evidence["company_type"] = args.type
        data = assess(evidence)
        if args.out:
            save_json(args.out, data)
            print("已保存：%s" % args.out)
        if args.json:
            _emit(data)
        else:
            print(render_assessment(data), end="")


def _resume_for(args):
    profile = load_profile(_profile_path(args))
    if args.jobs:
        job = _pick_job(load_jobs(args.jobs), args)
    elif args.jd:
        job = parse_job(args.jd)
    else:
        job = parse_job(args.title or "目标岗位", {"title": args.title or "目标岗位",
                                                  "company": args.company or ""})
    return profile, job


def cmd_resume(args):
    profile, job = _resume_for(args)
    resume = build_resume(profile, job, lang=args.lang, style=args.style)
    text = render_markdown(resume)
    if args.cover:
        text += "\n---\n\n## 求职信\n\n" + cover_letter(profile, job, args.lang)
    ats = None
    if args.ats:
        ats = ats_check(text, job, profile)
        text += "\n---\n\n## ATS 自检\n\n" + json.dumps(ats, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        print("已保存：%s" % _write_out(args.out, text))
    if args.html:
        print("已保存：%s" % _write_out(args.html, render_html(resume)))
    if args.json:
        _emit({"resume": resume, "ats": ats})
    elif not args.out:
        print(text, end="")
    if ats and not args.json:
        print("ATS：%s（%d 分，关键词覆盖 %d%%）" % (
            ats.get("file_name"), ats.get("score", 0), ats.get("keyword_coverage", 0)))


def cmd_forms(args):
    profile = load_profile(_profile_path(args))
    fields = load_json(args.fields, None)
    if fields is None:
        raise SystemExit("需要 --fields fields.json")
    if isinstance(fields, dict):
        fields = fields.get("fields") or []
    consent = [x.strip() for x in (args.consent or "").split(",") if x.strip()]
    job = None
    if args.job_file:
        job = _pick_job(load_jobs(args.job_file), args).to_dict()
    plan = build_fill_plan(profile, fields, consent=consent, job=job, url=args.url)
    if args.out:
        save_json(args.out, plan)
        print("已保存：%s" % args.out)
    if args.json:
        _emit(plan)
    else:
        print(render_plan(plan), end="")
    if args.verify:
        observed = load_json(args.verify, {}) or {}
        report = verify_report(plan, observed)
        print("\n## 回读校验\n")
        print(report["message"])


def cmd_verify_fill(args):
    plan = load_json(args.plan, None)
    if plan is None:
        raise SystemExit("需要 --plan plan.json")
    observed = load_json(args.observed, {}) or {}
    report = verify_report(plan, observed)
    if args.json:
        _emit(report)
    else:
        print(report["message"])
        for item in report["mismatched"]:
            print("- %s：计划 %s / 页面 %s" % (item["field"]["label"], item["field"]["value"],
                                             item["observed"]))
        for item in report["missing"]:
            print("- %s：未回读到" % item["label"])


def cmd_tracker(args):
    board = load_board(_board_path(args))
    if args.action == "add":
        jobs = load_jobs(args.jobs) if args.jobs else []
        job = _pick_job(jobs, args).to_dict() if jobs else {
            "title": args.title, "company": args.company, "location": args.location,
            "salary_text": args.salary, "url": args.url,
        }
        app = add_application(board, job, status=args.status, notes=args.notes or "")
        save_board(board, _board_path(args))
        print("已加入看板：%s（%s · %s）" % (app["id"], app["company"], app["title"]))
    elif args.action == "update":
        app = update_status(board, args.id, args.status, note=args.notes or "")
        save_board(board, _board_path(args))
        print("已更新：%s → %s（%s）" % (app["id"], app["status"], app.get("next_action", "")))
    elif args.action == "interview":
        app = set_interview(board, args.id, args.when, note=args.notes or "")
        save_board(board, _board_path(args))
        print("已记录面试：%s（%s）" % (app["id"], app["interview_at"]))
    elif args.action == "list":
        if args.json:
            _emit(board)
        else:
            print(render_board(board, only_active=args.active), end="")
    elif args.action == "due":
        print(render_due(board), end="")
    elif args.action == "stats":
        _emit(stats(board))
    elif args.action == "export":
        if args.ics:
            target = args.out or str(home_dir() / "job-hunter.ics")
            result = build_calendar(board, target,
                                    include_followups=not args.no_followups,
                                    include_interviews=not args.no_interviews)
            if args.json:
                _emit(result)
            else:
                print(result["markdown"], end="")
        else:
            if not args.out:
                raise SystemExit("CSV 导出需要 --out 文件；导出日历经用 --ics")
            print("已导出：%s" % export_csv(board, args.out))


def _interview_args(args):
    profile = load_profile(_profile_path(args))
    job = None
    if args.jobs:
        job = _pick_job(load_jobs(args.jobs), args).to_dict()
    elif args.jd:
        job = parse_job(args.jd).to_dict()
    return profile, job


def cmd_interview(args):
    profile, job = _interview_args(args)
    if args.action == "star":
        result = star_skeleton(profile, job)
        _emit(result) if args.json else print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    if args.action == "salary":
        offer = load_json(args.offer, {}) if args.offer else {}
        result = salary_plan(profile, job, offer)
        _emit(result) if args.json else print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    if args.action == "followup":
        context = load_json(args.context, {}) if args.context else {}
        print(follow_up_text(args.kind, context))
        return
    if args.action == "debrief":
        notes = args.text or (read_text(args.file) if args.file else "")
        result = debrief(notes)
        _emit(result) if args.json else print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    pack = select_questions(profile, job, args.stage, args.limit)
    if args.json:
        _emit(pack)
    else:
        print(render_pack(pack, profile, job), end="")


def cmd_report(args):
    profile = load_profile(_profile_path(args))
    ranked, board = None, None
    if args.jobs:
        ranked = rank(profile, load_jobs(args.jobs))
    if args.board is not None:
        board = load_board(Path(args.board) if args.board else None)
    content = full_briefing(profile, ranked, board)
    if args.out:
        print("已保存：%s" % _write_out(args.out, content))
    else:
        print(content, end="")
    if args.checklist and ranked:
        print(delivery_checklist(profile, None, ranked[0]), end="")


def cmd_offer(args):
    offers = load_json(args.offers, None)
    if offers is None:
        raise SystemExit("需要 --offers offers.json")
    if isinstance(offers, dict):
        offers = offers.get("offers") or []
    weights = load_json(args.weights, {}) if args.weights else {}
    profile = None
    if args.profile and Path(args.profile).is_file():
        profile = load_profile(Path(args.profile))
    result = offer_compare(offers, profile, weights)
    if args.out:
        print("已保存：%s" % _write_out(args.out, result["markdown"]))
    if args.json:
        _emit(result)
    else:
        print(result["markdown"], end="")


def cmd_timeline(args):
    result = timeline_plan(args.type, args.start, args.weeks, args.deadline)
    if args.out:
        print("已保存：%s" % _write_out(args.out, result["markdown"]))
    if args.json:
        _emit(result)
    else:
        print(result["markdown"], end="")


def cmd_demo(args):
    root = Path(args.out) if args.out else home_dir() / "demo"
    root.mkdir(parents=True, exist_ok=True)
    profile_path = root / "profile.json"
    save_profile(profile_path, sample_profile(args.kind))
    demo_jobs = load_json(Path(__file__).resolve().parent.parent / "data" / "demo_jobs.json", [])
    jobs_path = root / "jobs.json"
    save_json(jobs_path, demo_jobs)
    print("演示档案：%s" % profile_path)
    print("演示岗位：%s（%d 条，均为虚构）" % (jobs_path, len(demo_jobs)))
    print("下一步：python -m jobhunter match --profile \"%s\" --jobs \"%s\"" % (profile_path, jobs_path))


def build_parser():
    parser = argparse.ArgumentParser(prog="jobhunter", description="求职军师引擎（本地、可解释、无外联）")
    parser.add_argument("--version", action="version", version="jobhunter %s" % __version__)
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("init", help="创建空档案或演示档案")
    p.add_argument("--profile", default="")
    p.add_argument("--kind", choices=["experienced", "campus"], default="experienced")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("profile", help="查看/校验/更新档案")
    p.add_argument("action", choices=["show", "validate", "update", "summary"])
    p.add_argument("--profile", default="")
    p.add_argument("--patch", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_profile)

    p = sub.add_parser("search", help="生成检索式与平台入口")
    p.add_argument("--profile", default="")
    p.add_argument("--type", choices=["campus", "experienced", "intern", "public_sector", "part_time", "freelance"], default="")
    p.add_argument("--max-queries", type=int, default=14)
    p.add_argument("--channels", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("parse-jd", help="解析单条 JD 文本")
    p.add_argument("--file", default="")
    p.add_argument("--text", default="")
    p.add_argument("--meta", default="")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_parse_jd)

    p = sub.add_parser("match", help="对岗位列表打分排序")
    p.add_argument("--profile", default="")
    p.add_argument("--jobs", required=True)
    p.add_argument("--limit", type=int, default=15)
    p.add_argument("--detail", action="store_true")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_match)

    p = sub.add_parser("company", help="背调清单与证据评估")
    p.add_argument("action", choices=["checklist", "assess"])
    p.add_argument("--type", default="")
    p.add_argument("--company", default="")
    p.add_argument("--evidence", default="")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_company)

    p = sub.add_parser("resume", help="按岗位生成定制简历")
    p.add_argument("--profile", default="")
    p.add_argument("--jobs", default="")
    p.add_argument("--job-index", type=int, default=1)
    p.add_argument("--job-id", default="")
    p.add_argument("--jd", default="")
    p.add_argument("--title", default="")
    p.add_argument("--company", default="")
    p.add_argument("--lang", choices=["zh", "en"], default="zh")
    p.add_argument("--style", choices=["professional", "concise"], default="professional")
    p.add_argument("--out", default="")
    p.add_argument("--html", default="")
    p.add_argument("--cover", action="store_true")
    p.add_argument("--ats", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_resume)

    p = sub.add_parser("forms", help="生成网申填写计划")
    p.add_argument("--profile", default="")
    p.add_argument("--fields", required=True)
    p.add_argument("--url", default="")
    p.add_argument("--consent", default="")
    p.add_argument("--job-file", default="")
    p.add_argument("--job-index", type=int, default=1)
    p.add_argument("--job-id", default="")
    p.add_argument("--out", default="")
    p.add_argument("--verify", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_forms)

    p = sub.add_parser("verify-fill", help="对照页面回读结果校验填写")
    p.add_argument("--plan", required=True)
    p.add_argument("--observed", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_verify_fill)

    p = sub.add_parser("tracker", help="投递看板")
    p.add_argument("action", choices=["add", "update", "interview", "list", "due", "stats", "export"])
    p.add_argument("--board", default="")
    p.add_argument("--jobs", default="")
    p.add_argument("--job-index", type=int, default=1)
    p.add_argument("--job-id", default="")
    p.add_argument("--id", default="")
    p.add_argument("--title", default="")
    p.add_argument("--company", default="")
    p.add_argument("--location", default="")
    p.add_argument("--salary", default="")
    p.add_argument("--url", default="")
    p.add_argument("--status", default="saved")
    p.add_argument("--notes", default="")
    p.add_argument("--when", default="")
    p.add_argument("--active", action="store_true")
    p.add_argument("--ics", action="store_true", help="export 时导出 .ics 日历")
    p.add_argument("--no-followups", action="store_true", help="日历不含跟进待办")
    p.add_argument("--no-interviews", action="store_true", help="日历不含面试")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_tracker)

    p = sub.add_parser("interview", help="面试题包/STAR/谈薪/跟进/复盘")
    p.add_argument("action", choices=["pack", "star", "salary", "followup", "debrief"], default="pack", nargs="?")
    p.add_argument("--profile", default="")
    p.add_argument("--jobs", default="")
    p.add_argument("--job-index", type=int, default=1)
    p.add_argument("--job-id", default="")
    p.add_argument("--jd", default="")
    p.add_argument("--stage", default="")
    p.add_argument("--limit", type=int, default=18)
    p.add_argument("--offer", default="")
    p.add_argument("--kind", default="thank_you")
    p.add_argument("--context", default="")
    p.add_argument("--file", default="")
    p.add_argument("--text", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_interview)

    p = sub.add_parser("report", help="生成完整作战简报")
    p.add_argument("--profile", default="")
    p.add_argument("--jobs", default="")
    p.add_argument("--board", default="")
    p.add_argument("--out", default="")
    p.add_argument("--checklist", action="store_true")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("offer", help="比较多个 offer 的总包与决策维度")
    p.add_argument("--offers", required=True, help="offers.json（数组或含 offers 的对象）")
    p.add_argument("--profile", default="")
    p.add_argument("--weights", default="", help="覆盖评分的 weights.json")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_offer)

    p = sub.add_parser("timeline", help="生成带日期的求职节奏计划")
    p.add_argument("--type", choices=["campus", "experienced", "intern", "public_sector",
                                      "part_time", "freelance"], default="experienced")
    p.add_argument("--start", default="", help="开始日期 YYYY-MM-DD，默认今天")
    p.add_argument("--weeks", type=int, default=0, help="规划周数，默认按类型")
    p.add_argument("--deadline", default="", help="目标截止日期 YYYY-MM-DD")
    p.add_argument("--out", default="")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_timeline)

    p = sub.add_parser("demo", help="创建虚构演示数据")
    p.add_argument("--kind", choices=["experienced", "campus"], default="experienced")
    p.add_argument("--out", default="")
    p.set_defaults(func=cmd_demo)
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 0
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# LOGGING_AND_COMMENTS_DECISIONS
# CLI prints results, not logs. Errors go through SystemExit with a one-line cause
# so an agent can surface them without a traceback. JSON mode exists for MCP/agents;
# human mode is Markdown. Personal data is never printed unless the user asked for
# profile show/summary explicitly.
