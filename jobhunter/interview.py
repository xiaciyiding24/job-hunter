# -*- coding: utf-8 -*-
"""Interview coaching: question packs, STAR skeletons, salary scripts, follow-ups."""
from __future__ import annotations

import re

from .profile import expected_annual, normalize_profile, years_experience
from .util import compact, data_dir, load_json, norm_key, norm_text

_BANK = None

TITLE_HINTS = {
    "backend": ("后端", "服务端", "java", "golang", "go开发", "python开发", "架构师", "开发工程师"),
    "frontend": ("前端", "web前端", "h5", "frontend", "front-end"),
    "fullstack": ("全栈", "full stack", "fullstack"),
    "mobile": ("android", "ios", "移动端", "客户端开发", "mobile"),
    "data": ("数据", "分析师", "bi", "数仓", "数据科学", "data analyst", "data scientist"),
    "ai": ("算法", "机器学习", "人工智能", "大模型", "nlp", "cv", "算法工程师", "machine learning"),
    "test": ("测试", "qa", "质量", "test engineer", "sdet"),
    "devops": ("运维", "sre", "devops", "系统工程师"),
    "game": ("游戏", "unity", "unreal", "引擎", "game"),
    "product": ("产品", "pm", "产品经理", "product manager"),
    "design": ("设计", "ui", "ux", "交互", "视觉", "designer"),
    "operations": ("运营", "增长", "operations", "growth"),
    "marketing": ("市场", "品牌", "公关", "投放", "marketing", "seo", "sem", "brand", "campaign"),
    "sales": ("销售", "商务", "bd", "客户经理", "sales", "account executive", "business development"),
    "finance": ("财务", "会计", "金融", "投资", "审计", "风控", "finance", "accounting", "auditor"),
    "hr": ("人力", "招聘", "hr", "薪酬", "组织发展", "recruiter", "talent acquisition"),
    "legal": ("法务", "律师", "合规", "legal", "compliance"),
    "supply_chain": ("供应链", "物流", "仓储", "计划", "supply chain", "logistics"),
    "manufacturing": ("制造", "生产", "工艺", "质量工程", "设备", "manufacturing", "production"),
    "healthcare": ("医生", "护士", "药师", "临床", "医疗", "healthcare", "nurse"),
    "education": ("教师", "老师", "教研", "课程", "培训", "teacher", "instructor", "tutor"),
    "public_sector": ("公务员", "事业单位", "选调", "社区", "基层", "窗口", "编制",
                      "civil service", "public sector"),
    "project": ("项目经理", "项目管理", "pmo", "交付", "project manager"),
    "content": ("内容", "编辑", "新媒体", "视频", "文案", "content", "editor", "copywriter"),
    "ecommerce": ("电商", "店铺", "直播运营", "ecommerce", "e-commerce"),
    "procurement": ("采购", "供应商", "招标", "procurement", "buyer"),
    "construction": ("建筑", "土木", "工程管理", "施工", "civil engineer", "construction"),
    "embedded": ("嵌入式", "单片机", "驱动", "固件", "embedded"),
    "desktop": ("客户端", "桌面", "windows开发", "desktop"),
    "ai_application": ("大模型", "llm", "aigc", "智能体", "agent", "rag"),
    "data_governance": ("数据合规", "隐私", "数据治理", "合规"),
    "overseas": ("出海", "海外", "跨境", "国际化"),
    "new_energy": ("新能源", "储能", "光伏", "电池", "双碳"),
}

STAGE_ALIASES = {
    "hr": "hr", "初筛": "hr", "初面": "hr", "hr面": "hr",
    "业务": "hiring_manager", "业务面": "hiring_manager", "manager": "hiring_manager",
    "主管面": "hiring_manager", "leader": "hiring_manager", "hiring_manager": "hiring_manager",
    "交叉": "cross", "交叉面": "cross", "cross": "cross",
    "高管": "executive", "高管面": "executive", "executive": "executive", "老板面": "executive",
    "技术": "technical", "技术面": "technical", "technical": "technical",
    "案例": "case", "case": "case", "群面": "group", "无领导": "group", "group": "group",
    "公务员": "public_sector", "事业单位": "public_sector", "结构化": "public_sector",
    "public": "public_sector", "public_sector": "public_sector",
    "终面": "final", "谈薪": "final", "final": "final",
    "压力": "pressure", "压力面": "pressure", "pressure": "pressure",
    "ai": "ai_video", "ai面": "ai_video", "视频面": "ai_video", "异步面试": "ai_video",
    "机器面": "ai_video", "ai_video": "ai_video",
    "笔试": "assessment", "测评": "assessment", "在线测评": "assessment",
    "网测": "assessment", "assessment": "assessment",
}

STAR_FIELDS = [
    ("situation", "S 背景", "当时是什么业务/项目背景，约束条件是什么（时间、人力、预算）"),
    ("task", "T 任务", "你个人被要求达成什么目标，成功标准是什么"),
    ("action", "A 行动", "你具体做了什么（按步骤写，突出只有你做的部分）"),
    ("result", "R 结果", "可量化的结果与影响，以及你个人的贡献占比"),
    ("reflection", "复盘", "如果重来一次你会改什么，为什么"),
]


def bank():
    global _BANK
    if _BANK is None:
        _BANK = load_json(data_dir() / "interview_bank.json", {}) or {}
    return _BANK


def _families():
    lex = load_json(data_dir() / "skills_lexicon.json", {}) or {}
    return lex.get("role_families") or {}


def _job_get(job, key, default=None):
    if isinstance(job, dict):
        return job.get(key, default)
    return getattr(job, key, default)


def pick_family(profile, job=None):
    """Return (family_key, info, reason) by title hints then skill overlap.

    The actual job title wins over the profile's target titles: interview focus
    must follow the role being interviewed for, not the candidate's wish list.
    """
    p = normalize_profile(profile)
    job = job or {}
    title = norm_text(_job_get(job, "title") or "") or norm_text(
        "、".join(p["job_search"].get("target_titles") or []))
    if _job_type(p, job) == "public_sector":
        return ("public_sector", _families().get("public_sector", {}),
                "岗位类型为公务员/事业单位，按体制内结构化面试准备")
    text = norm_text(" ".join([
        _job_get(job, "title") or "", _job_get(job, "industry") or "",
        " ".join(_job_get(job, "skills_required") or []), _job_get(job, "raw_text") or "",
        " ".join(p["skills"].get("technical") or []),
        " ".join(p["skills"].get("tools") or []),
    ]))
    best, best_score, best_reason = None, 0, ""
    for key, info in _families().items():
        score, reason = 0, []
        for hint in TITLE_HINTS.get(key, ()):
            if norm_text(hint) and norm_text(hint) in title:
                score += 30
                reason.append("岗位名称命中「%s」" % hint)
                break
        if norm_text(info.get("name", "")) and norm_text(info["name"]) in title:
            score += 25
            reason.append("岗位名称命中「%s」" % info["name"])
        hits = [s for s in info.get("core", []) if norm_key(s) and norm_key(s) in norm_key(text)]
        score += min(len(hits), 6) * 8
        if hits:
            reason.append("技能命中 " + "、".join(hits[:4]))
        if p["job_search"].get("type") == "public_sector" and key == "public_sector":
            score += 40
            reason.append("求职类型为公务员/事业单位")
        if score > best_score:
            best, best_score, best_reason = key, score, "；".join(reason)
    if not best:
        return "general", _families().get("general", {}), "未识别出明确岗位族，按通用职能准备"
    return best, _families()[best], best_reason


def _job_type(profile, job):
    job = job or {}
    explicit = norm_text(_job_get(job, "job_type"))
    if explicit in ("campus", "experienced", "intern", "public_sector", "part_time", "freelance"):
        return explicit
    if explicit in ("校招", "校园招聘"):
        return "campus"
    if explicit in ("社招", "社会招聘"):
        return "experienced"
    if explicit in ("公务员", "事业单位"):
        return "public_sector"
    return normalize_profile(profile)["job_search"].get("type") or "experienced"


def _needs_english(profile, job):
    """English questions only when the role itself signals English usage."""
    job = job or {}
    text = norm_text(" ".join([_job_get(job, "title") or "", _job_get(job, "raw_text") or "",
                               " ".join(_job_get(job, "requirements") or []),
                               _job_get(job, "company_type") or ""]))
    if any(x in text for x in ("english", "english-speaking", "fluent", "外企",
                               "foreign", "global", "英语", "英文", "bilingual")):
        return True
    if norm_text(_job_get(job, "company_type")) in ("foreign", "joint_venture"):
        return True
    return any(x in s for s in normalize_profile(profile)["skills"].get("languages") or []
               for x in ("雅思", "托福", "ielts", "toefl"))


def select_questions(profile, job=None, stage=None, limit=18):
    p = normalize_profile(profile)
    jt = _job_type(p, job)
    family, info, reason = pick_family(p, job)
    stage_key = STAGE_ALIASES.get(norm_text(stage)) if stage else None
    english = _needs_english(p, job)
    picked = []
    for q in bank().get("questions", []):
        types = q.get("job_types") or []
        if jt not in types and not (jt == "intern" and "campus" in types):
            if not (jt == "public_sector" and "public_sector" in types):
                continue
        if family == "product" and "product" in types:
            pass
        elif family != "product" and "product" in types and jt not in types:
            continue
        if stage_key and stage_key not in (q.get("stages") or []):
            if not (stage_key == "hr" and "final" in (q.get("stages") or [])):
                continue
        if not english and q["id"] in ("english_intro", "global_team"):
            continue
        picked.append(q)
    # Keep a stable, coaching-friendly order: opening -> experience -> ability ->
    # role specific -> closing, then trim.
    order = ["开场", "经历", "能力", "离职", "校招", "公考", "外企", "技术", "案例",
             "AI面", "测评", "压力", "收尾"]
    if english:
        order = ["开场", "外企", "经历", "能力", "离职", "校招", "公考", "技术", "案例",
                 "AI面", "测评", "压力", "收尾"]
    picked.sort(key=lambda q: order.index(q.get("category")) if q.get("category") in order else 99)
    if limit and len(picked) > limit:
        # Always keep the closing questions, drop from the middle.
        head, tail = picked[: max(1, limit - 2)], [q for q in picked if q.get("category") == "收尾"][:2]
        picked = (head + tail)[:limit]
    return {
        "family": family,
        "family_name": info.get("name", family),
        "family_reason": reason,
        "interview_focus": info.get("interview_focus") or [],
        "resume_emphasis": info.get("resume_emphasis") or "",
        "job_type": jt,
        "stage": stage_key or "all",
        "english": english,
        "questions": picked,
    }


def _pick_story(profile, job):
    """Choose the experience/project most relevant to the job text."""
    p = normalize_profile(profile)
    job_text = norm_key(" ".join([_job_get(job, "title") or "",
                                 " ".join(_job_get(job, "skills_required") or [])]))
    best, best_score = None, -1
    for kind in ("projects", "experiences", "internships"):
        for item in p.get(kind) or []:
            text = " ".join([item.get("name") or item.get("company") or "",
                             item.get("role") or item.get("title") or "",
                             " ".join(item.get("responsibilities") or []),
                             " ".join(item.get("achievements") or []),
                             item.get("description") or ""])
            score = 0
            keys = [k for k in re.split(r"[、,，/\s]+", text) if len(k) >= 2]
            for key in keys:
                if norm_key(key) and norm_key(key) in job_text:
                    score += 3
            if item.get("achievements"):
                score += 2
            if score > best_score:
                best, best_score = (kind, item), score
    return best


def star_skeleton(profile, job=None):
    """Fill what the profile already supports; leave explicit blanks elsewhere."""
    picked = _pick_story(profile, job)
    if not picked:
        return {
            "title": "（尚无可用经历，请先补充一段项目或实习）",
            "source": "",
            "bullets": [{"key": k, "label": label, "text": "", "hint": hint,
                         "missing": True} for k, label, hint in STAR_FIELDS],
            "coaching": ["从课程项目、竞赛、志愿活动或兼职中选一个真实经历",
                         "每个字段只写你本人做的部分"],
        }
    kind, item = picked
    name = item.get("name") or item.get("company") or "未命名经历"
    role = item.get("role") or item.get("title") or ""
    duties = [compact(x) for x in item.get("responsibilities") or [] if compact(x)]
    results = [compact(x) for x in item.get("achievements") or [] if compact(x)]
    desc = compact(item.get("description"))
    bullets = [
        {"key": "situation", "label": "S 背景",
         "text": desc or ("在%s担任%s期间" % (name, role) if role else "在%s期间" % name),
         "hint": STAR_FIELDS[0][2], "missing": not (desc or name)},
        {"key": "task", "label": "T 任务",
         "text": duties[0] if duties else "",
         "hint": STAR_FIELDS[1][2], "missing": not duties},
        {"key": "action", "label": "A 行动",
         "text": "\n".join("- " + x for x in duties[1:]) if len(duties) > 1 else "",
         "hint": STAR_FIELDS[2][2], "missing": len(duties) < 2},
        {"key": "result", "label": "R 结果",
         "text": "\n".join("- " + x for x in results),
         "hint": STAR_FIELDS[3][2], "missing": not results},
        {"key": "reflection", "label": "复盘",
         "text": "",
         "hint": STAR_FIELDS[4][2], "missing": True},
    ]
    coaching = []
    if not results:
        coaching.append("补一个可验证的结果：效率/转化/成本/质量/覆盖人数，注明口径")
    if len(duties) < 2:
        coaching.append("把动作拆成 2-3 步，写清你做了什么决策")
    if not any(re.search(r"\d", x) for x in results):
        coaching.append("结果里加入数字；没有精确数字就用区间或排名，并说明来源")
    return {"title": "%s · %s" % (name, role) if role else name,
            "source": kind, "bullets": bullets, "coaching": coaching}


def salary_plan(profile, job=None, offer=None):
    p = normalize_profile(profile)
    emin, emax = expected_annual(p)
    months = int(p["job_search"].get("salary_months") or 12)
    walk_away = emin
    target = emax or int(emin * 1.15)
    stretch = int(round(target * 1.15))
    job = job or {}
    offer = offer or {}
    job_salary = _job_get(job, "salary", {}) or {}
    data = {
        "expected_annual": [emin, emax],
        "walk_away": walk_away,
        "target": target,
        "stretch": stretch,
        "months": months,
        "monthly": [round(walk_away / months) if walk_away else 0,
                    round(target / months) if target else 0],
        "job_range": [job_salary.get("annual_min"), job_salary.get("annual_max")],
        "offer_annual": offer.get("annual") or 0,
        "leverage": [],
        "scripts": {},
        "questions": bank().get("salary_scripts") and [
            "岗位的薪资结构与发放节奏？",
            "月薪×几薪，年终奖的计算口径与历史兑现情况？",
            "社保公积金的缴纳基数？",
            "签字费、 relocation、调薪周期与绩效系数？",
            "职级与汇报线，试用期比例？",
        ],
        "principles": [
            "先确认总包再谈月薪，月数、奖金、补贴都要折算",
            "先让对方给区间；必须先报时，报区间并绑定职责范围",
            "walk-away 不写进对话，只作为自己的决策线",
            "任何口头承诺都要落到 offer 邮件或合同",
        ],
    }
    if not (emin or emax):
        data["warning"] = "档案未填写期望薪资，先补充 salary_min / salary_max 再谈"
    if data["job_range"][0] and emax and emax < data["job_range"][0]:
        data["leverage"].append("你的期望上限低于岗位区间下限，说明报价可能偏低：先确认职责范围再调整")
    if data["offer_annual"] and emin:
        gap = data["offer_annual"] - emin
        data["leverage"].append("offer 年薪与期望下限相差 %+d 元（%+.0f%%）" % (
            gap, gap / emin * 100))
    scripts = bank().get("salary_scripts") or {}
    fmt = {"min": "%d" % round(emin / months) if emin else "[待填]",
           "max": "%d" % round(emax / months) if emax else "[待填]",
           "months": months,
           "target": "%d" % round(target / months) if target else "[待填]"}
    for key, text in scripts.items():
        for k, v in fmt.items():
            text = text.replace("{%s}" % k, str(v))
        data["scripts"][key] = text
    return data


def follow_up_text(kind="thank_you", context=None):
    templates = bank().get("followups") or {}
    if kind not in templates:
        raise ValueError("未知跟进模板：%s" % kind)
    ctx = {k: compact(v) or "[待补充]" for k, v in (context or {}).items()}
    defaults = {"name": "[你的姓名]", "job": "[岗位]", "company": "[公司]",
                "date": "[面试日期]", "interviewer": "[面试官]", "point": "[聊到的具体话题]",
                "strength": "[你的相关优势]", "phone": "[手机]", "hr": "[HR]",
                "open_item": "[待确认事项]"}
    defaults.update(ctx)
    return templates[kind].format(**defaults)


def debrief(notes):
    """Turn raw post-interview notes into risks and next actions."""
    text = norm_text(notes)
    risks = []
    rules = [
        (("没答上", "答不上", "不会", "卡住", "没准备"), "有未答好的问题：把这些题写进题库，补证据后再练一遍"),
        (("不清楚", "不了解", "没听清"), "暴露了信息缺口：面试前必须查清岗位、业务与流程"),
        (("紧张", "语速", "大脑空白"), "表达状态受影响：下次用 STAR 卡片做 3 轮出声模拟"),
        (("薪资没谈", "没问薪资", "忘了问"), "关键信息未确认：24 小时内用邮件追问薪资结构与流程"),
        (("加班", "996", "大小周"), "工作强度信号出现：核对合同、考勤与加班费口径，必要时重新评估"),
        (("外包", "派遣", "驻场"), "用工形式风险：确认劳动合同主体、社保缴纳方与岗位归属"),
        (("领导", "汇报", "团队"), "组织信息仍不足：下一次优先问汇报线、团队规模与人员流动"),
        (("等通知", "等消息", "没给时间"), "时间表不明确：发跟进邮件要求一个明确的结果日期"),
    ]
    for needles, advice in rules:
        if any(n in text for n in needles):
            risks.append(advice)
    actions = list(bank().get("debrief") or [])
    actions.append("24 小时内发送感谢信，附上一条补充材料或一个未答好的问题的简要补充")
    actions.append("把本轮问答原文（问题 + 你的回答要点）存入投递记录，标注下次改进点")
    return {"risks": risks or ["未从记录中识别出明确风险，仍建议按清单逐项复盘"],
            "actions": actions, "notes": compact(notes)}


def render_pack(pack, profile=None, job=None):
    lines = ["## 面试准备包", ""]
    lines.append("- 岗位族：%s（%s）" % (pack.get("family_name"), pack.get("family_reason") or "按通用岗位准备"))
    lines.append("- 类型/轮次：%s / %s" % (pack.get("job_type"), pack.get("stage")))
    if pack.get("interview_focus"):
        lines.append("- 重点考察：%s" % "、".join(pack["interview_focus"]))
    if pack.get("resume_emphasis"):
        lines.append("- 简历强调：%s" % pack["resume_emphasis"])
    lines.append("")
    current = None
    for q in pack.get("questions") or []:
        if q.get("category") != current:
            current = q.get("category")
            lines.append("### %s" % current)
        lines.append("")
        lines.append("**%s**" % q["question"])
        if pack.get("english") and q.get("question_en") and q["id"] in ("english_intro", "global_team"):
            lines.append("_%s_" % q["question_en"])
        lines.append("- 考察：%s" % q.get("intent", ""))
        lines.append("- 回答骨架：%s" % q.get("answer_hint", ""))
        if q.get("red_flags"):
            lines.append("- 避免：%s" % "；".join(q["red_flags"]))
        if q.get("followups"):
            lines.append("- 可能追问：%s" % "；".join(q["followups"]))
        lines.append("")
    ask = bank().get("ask_company") or []
    if ask:
        lines.append("### 反问清单")
        lines.append("")
        for theme in ask:
            lines.append("- **%s**：%s" % (theme.get("theme"), "；".join(theme.get("questions") or [])))
        lines.append("")
    if profile is not None:
        star = star_skeleton(profile, job)
        lines.append("### STAR 素材：%s" % star["title"])
        lines.append("")
        for b in star["bullets"]:
            mark = "（待补）" if b["missing"] else ""
            lines.append("- **%s**%s：%s" % (b["label"], mark, b["text"] or ""))
        if star["coaching"]:
            lines.append("")
            lines.append("补强：" + "；".join(star["coaching"]))
        lines.append("")
    lines.append("> 所有答案必须用你的真实经历填充；本包只给结构和追问，不代写事实。")
    return "\n".join(lines).strip() + "\n"


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. Question selection is deterministic and explainable (family_reason),
# so a user can see why a question set was chosen. STAR skeletons deliberately leave
# blanks instead of inventing examples; salary scripts only substitute numbers from
# the user's own profile, never market guesses.
