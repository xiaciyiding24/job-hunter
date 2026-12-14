# -*- coding: utf-8 -*-
"""Job-posting parsing: normalise a pasted JD or a JSON record.

Parsing is deterministic and conservative: unknown fields stay empty instead of
being guessed, and every red flag carries the evidence snippet it matched.
"""
from __future__ import annotations

import re

from .models import JobPosting
from .util import (compact, data_dir, load_json, norm_text, parse_salary, stable_id,
                   unique)

_LEXICON = None
_CITIES = None

DEGREE_ORDER = {"不限": 0, "高中": 1, "中专": 2, "大专": 3, "本科": 4, "硕士": 5, "博士": 6}
DEGREE_ALIASES = {
    "博士": ["博士", "phd", "doctor"],
    "硕士": ["硕士", "研究生", "master", "mba"],
    "本科": ["本科", "学士", "bachelor"],
    "大专": ["大专", "专科", "高职"],
    "中专": ["中专", "中职", "技校"],
    "高中": ["高中"],
    "不限": ["学历不限", "不限学历"],
}

RED_FLAG_RULES = [
    ("fee_any", "要求候选人支付费用/押金/扣证件", ["押金", "保证金", "服装费", "培训费", "资料费", "内推费", "扣证件", "扣押身份证"]),
    ("training_loan", "培训贷/先学后付/包就业", ["培训贷", "先学后付", "包就业", "包分配", "分期学费", "招转培"]),
    ("pyramid", "拉人头/层级返利", ["拉人头", "发展下线", "层级返利", "团队计酬"]),
    ("overseas_scam", "境外高薪且信息不透明", ["境外高薪", "包机票", "缅北", "柬埔寨", "无经验高薪"]),
    ("deposit_contract", "合同含押金/违约金/扣证条款", ["合同押金", "违约金", "扣身份证", "扣押毕业证"]),
    ("social_insurance_missing", "不缴社保", ["不交社保", "不缴社保", "没有社保", "社保自理", "试用期不交社保"]),
    ("commission_only", "无底薪/纯提成", ["无底薪", "纯提成", "零底薪"]),
    ("996", "996/007/大小周", ["996", "007", "大小周", "单休"]),
    ("bait_and_switch", "岗位可能被调整", ["储备干部", "先做别的", "轮岗", "招a做b"]),
    ("outsourced", "外包/派遣/驻场", ["外包", "派遣", "驻场", "人力外包"]),
]
WARNING_RULES = [
    ("no_salary", "薪资未披露或面议", ["薪资面议", "待遇面议", "面议"]),
    ("urgent", "急招/长期招聘，需确认编制与预算", ["急招", "长期招聘", "常年招聘", "大量招人"]),
    ("vague", "职责或要求写得空泛", ["岗位职责不详", "要求不限", "工作内容面议"]),
    ("discrimination", "出现与岗位无关的限定条件", ["仅限男性", "仅限女性", "限 35 岁以下", "限35岁以下", "不招已婚", "不招女性"]),
    ("age", "年龄限制需核对是否与岗位相关", ["年龄 35", "年龄35", "35 岁以下", "35岁以下"]),
    ("high_pressure", "强调抗压/狼性，需核实工时", ["抗压能力强", "狼性", "能接受高强度"]),
]
REQ_LINE = re.compile(r"任职要求|岗位要求|职位要求|任职资格|招聘条件|熟悉|掌握|精通|了解|具备|优先|加分|经验")
ACRONYM_STOP = {
    "jd", "hr", "hrbp", "kpi", "okr", "ceo", "cto", "cfo", "coo", "cmo", "vp",
    "pm", "ui", "ux", "qa", "it", "ai", "oa", "erp", "sop", "roi", "gmv",
    "dau", "mau", "b2b", "b2c", "c2c", "o2o", "q1", "q2", "q3", "q4", "h1", "h2",
    "id", "url", "pc", "app", "ppt", "pdf", "excel", "word", "email",
}


def _lexicon():
    global _LEXICON
    if _LEXICON is None:
        raw = load_json(data_dir() / "skills_lexicon.json", {}) or {}
        _LEXICON = raw.get("skills", [])
    return _LEXICON


def _cities():
    global _CITIES
    if _CITIES is None:
        raw = load_json(data_dir() / "cities.json", {}) or {}
        _CITIES = sorted(set(raw.get("cities", [])), key=len, reverse=True)
    return _CITIES


def _alias_regex(alias):
    alias = compact(alias)
    if not alias:
        return None
    if re.fullmatch(r"[A-Za-z0-9+#.\- ]+", alias):
        escaped = re.escape(alias)
        return re.compile(r"(?<![A-Za-z0-9+#])%s(?![A-Za-z0-9+#])" % escaped, re.I)
    return re.compile(re.escape(alias), re.I)


def find_skills(text):
    text = norm_text(text)
    hits = {}
    for entry in _lexicon():
        canonical = entry.get("canonical", "")
        matched = []
        for alias in [canonical] + list(entry.get("aliases") or []):
            pattern = _alias_regex(alias)
            if pattern and pattern.search(text):
                matched.append(alias)
        if matched:
            hits[canonical] = {
                "canonical": canonical,
                "category": entry.get("category", ""),
                "families": entry.get("families", []),
                "matched": unique(matched)[:6],
            }
    return hits


def unknown_skill_terms(text):
    """Latin skill-like tokens in requirement lines that the lexicon cannot name.

    They are surfaced as a warning, never promoted to skills_required: the parser
    must not invent coverage, and the user has to confirm what the term means.
    """
    known = set()
    for entry in _lexicon():
        for alias in [entry.get("canonical", "")] + list(entry.get("aliases") or []):
            known.add(norm_text(alias))
    found, evidence = [], ""
    for line in str(text).splitlines():
        if not REQ_LINE.search(line):
            continue
        for m in re.finditer(r"(?<![A-Za-z0-9+#])([A-Za-z][A-Za-z0-9+#.\-]{1,14})(?![A-Za-z0-9+#])", line):
            token = m.group(1).strip(".-")
            if len(token) < 2 or len(token) > 15:
                continue
            if not (sum(1 for ch in token if ch.isupper()) >= 2 or re.search(r"\d", token)):
                continue
            low = norm_text(token)
            if low in ACRONYM_STOP or low in known:
                continue
            if any(len(k) >= 2 and (k in low or low in k) for k in known):
                continue
            found.append(token)
            if not evidence:
                evidence = compact(line)[:90]
    return unique(found), evidence


def extract_degree(text):
    low = norm_text(text)
    found = []
    for degree, aliases in DEGREE_ALIASES.items():
        for alias in aliases:
            if alias.lower() in low:
                found.append(degree)
                break
    if not found:
        return ""
    return max(found, key=lambda d: DEGREE_ORDER.get(d, 0))


def extract_years(text):
    low = norm_text(text)
    if re.search(r"经验不限|不限经验|应届|无经验", low):
        return 0.0, None
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|~|至)\s*(\d+(?:\.\d+)?)\s*年", low)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"(\d+(?:\.\d+)?)\s*年以[上内]?", low)
    if m:
        return float(m.group(1)), None
    m = re.search(r"(\d+(?:\.\d+)?)\s*年\+", low)
    if m:
        return float(m.group(1)), None
    return None, None


def extract_salary(text):
    lines = [ln for ln in str(text).splitlines() if re.search(r"\d|面议", ln)]
    candidates = []
    for line in lines:
        low = norm_text(line)
        if not re.search(r"薪|k|千|万|元|面议|月薪|年薪", low):
            continue
        parsed = parse_salary(line)
        if parsed["kind"] != "unknown":
            candidates.append(parsed)
    if not candidates:
        return parse_salary("")
    # prefer monthly/annual with explicit ranges
    candidates.sort(key=lambda x: (x["kind"] == "unknown", x["kind"] == "negotiable"))
    return candidates[0]


def extract_location(text, meta=None):
    meta = meta or {}
    if compact(meta.get("location")):
        return compact(meta["location"])
    low = norm_text(text)
    early = low[:400]
    for city in _cities():
        if city in early:
            return city
    for city in _cities():
        if city in low:
            return city
    return ""


def extract_job_type(text):
    low = norm_text(text)
    if re.search(r"公务员|国考|省考|选调生|事业单位|事业编|军队文职|三支一扶|西部计划|编制内", low):
        return "public_sector"
    if re.search(r"实习|intern|在校生|大三|大四", low):
        return "intern"
    if re.search(r"校招|校园招聘|应届生|管培生|秋招|春招", low):
        return "campus"
    if re.search(r"兼职|临时|小时工|日结", low):
        return "part_time"
    if re.search(r"自由职业|远程外包|freelance", low):
        return "freelance"
    return "experienced"


TYPE_RULES = [
    ("foreign", r"外企|外资|外商|跨国公司|美资|日资|欧企|mnc"),
    ("joint_venture", r"合资"),
    ("state_owned", r"国企|央企|国有企业|中央企业|国有控股|国资"),
    ("public_institution", r"事业单位|事业编|医院|学校|研究院|高校"),
    ("government", r"公务员|机关|政府|编制|选调"),
    ("bank", r"银行|证券|基金|保险|金融"),
    ("factory", r"工厂|制造|产线|车间"),
    ("school", r"学校|学院|中学|小学|幼儿园|培训机构"),
    ("hospital", r"医院|诊所|医疗"),
    ("startup", r"创业|初创|startup|a轮|b轮|天使轮"),
    ("platform", r"平台用工|骑手|网约车|众包"),
    ("ngo", r"社会组织|公益|基金会|ngo|协会"),
    ("private", r"民营|私企|有限公司|股份有限公司|科技公司"),
]


def extract_company_type(text, meta=None):
    meta = meta or {}
    if compact(meta.get("company_type")):
        return compact(meta["company_type"])
    low = norm_text(text)
    for key, pattern in TYPE_RULES:
        if re.search(pattern, low, re.I):
            return key
    return "unknown"


def extract_seniority(text):
    low = norm_text(text)
    if re.search(r"实习生|intern", low):
        return "实习"
    if re.search(r"总监|director|vp|负责人", low):
        return "总监/负责人"
    if re.search(r"经理|manager|主管", low):
        return "经理/主管"
    if re.search(r"专家|principal|架构师|资深|高级|senior", low):
        return "高级/专家"
    if re.search(r"初级|junior|助理|专员", low):
        return "初级"
    return ""


def _split_sections(text):
    """Return (responsibilities, requirements) by Chinese section headings."""
    lines = [compact(x) for x in str(text).splitlines()]
    resp, req = [], []
    mode = None
    for line in lines:
        if not line:
            continue
        low = norm_text(line)
        if re.search(r"岗位职责|工作职责|职位描述|工作内容|你将会做|职责描述|主要职责", low) and len(line) <= 30:
            mode = "resp"
            continue
        if re.search(r"任职要求|岗位要求|任职资格|职位要求|我们希望|能力要求|招聘条件", low) and len(line) <= 30:
            mode = "req"
            continue
        if re.search(r"福利|薪资|待遇|工作地点|公司介绍|关于我们|加分项|优先", low) and len(line) <= 24:
            mode = None
            continue
        if re.match(r"^([\-•·●*]|\d+[.、)）]|[（(]\d+[)）])\s*", line):
            item = re.sub(r"^([\-•·●*]|\d+[.、)）]|[（(]\d+[)）])\s*", "", line)
            if len(item) >= 4:
                (resp if mode == "resp" else req if mode == "req" else resp).append(item)
    if not resp and not req:
        for line in lines:
            if re.match(r"^([\-•·●*]|\d+[.、)）])\s*", line) and len(line) >= 6:
                resp.append(re.sub(r"^([\-•·●*]|\d+[.、)）])\s*", "", line))
    return resp[:30], req[:30]


def _rules(text, rules, kind):
    low = norm_text(text)
    out = []
    for rid, label, keywords in rules:
        for kw in keywords:
            idx = low.find(norm_text(kw))
            if idx >= 0:
                snippet = compact(str(text)[max(0, idx - 18):idx + len(kw) + 18])
                out.append({"id": rid, "label": label, "kind": kind,
                            "keyword": kw, "evidence": snippet})
                break
    return out


def _title_from(text, meta=None):
    meta = meta or {}
    if compact(meta.get("title")):
        return compact(meta["title"])
    for line in str(text).splitlines():
        line = compact(line)
        if not line:
            continue
        if len(line) <= 40 and not re.search(r"岗位职责|任职要求|公司简介|薪资", line):
            candidate = re.sub(r"^(急聘|招聘|诚聘|高薪招聘)[:：\s]*", "", line)
            candidate = re.sub(r"(招聘|急聘)$", "", candidate).strip(" -|·")
            if candidate:
                return candidate
    return ""


COMPANY_HINTS = re.compile(
    r"公司|集团|科技|网络|软件|信息|电子|传媒|咨询|教育|培训|物流|地产|置业|"
    r"银行|证券|基金|保险|医院|诊所|药业|生物|能源|制造|实业|贸易|商店|工厂|"
    r"学校|大学|学院|研究院|研究所|事务所|中心")


def _company_from(text, meta=None):
    meta = meta or {}
    if compact(meta.get("company")):
        return compact(meta["company"])
    m = re.search(r"(?:公司|企业|单位)(?:名称)?[:：]\s*([^\n，,。;；]{2,40})", str(text))
    if m:
        return compact(m.group(1))
    first = next((compact(x) for x in str(text).splitlines() if compact(x)), "")
    m = re.match(r"^(.{2,30}?)(?:招聘|诚聘|急聘)", first)
    if m and COMPANY_HINTS.search(m.group(1)):
        return compact(m.group(1))
    return ""


def parse_job(text, meta=None):
    """Parse one JD. `meta` may carry title/company/location/url/source/deadline."""
    meta = meta or {}
    text = str(text or "")
    if not text.strip():
        raise ValueError("岗位文本为空")
    resp, req = _split_sections(text)
    skills = find_skills(text)
    preferred = []
    markers = ("加分项", "优先", "plus", "nice to have")
    lines = str(text).splitlines()
    pref_text = []
    for idx, line in enumerate(lines):
        segments = re.split(r"[，。；;,、!?！？]", line)
        hits = [seg for seg in segments if any(marker in norm_text(seg) for marker in markers)]
        if hits:
            pref_text.extend(hits)
            heading = compact(line).endswith(("：", ":")) or (
                "加分项" in norm_text(line) and len(compact(line)) <= 24)
            if heading:
                pref_text.extend(lines[idx + 1: idx + 6])
    if pref_text:
        preferred = list(find_skills("\n".join(pref_text)).keys())
    required = [k for k in skills if k not in preferred]
    years_min, years_max = extract_years(text)
    salary = extract_salary(text)
    meta_salary = compact(meta.get("salary_text", ""))
    if meta_salary and salary.get("kind") == "unknown":
        salary = parse_salary(meta_salary)
    red_flags = _rules(text, RED_FLAG_RULES, "red_flag")
    warnings = _rules(text, WARNING_RULES, "warning")
    unknown, unknown_evidence = unknown_skill_terms(text)
    if unknown:
        warnings.append({"id": "unknown_skill_terms",
                         "label": "以下英文技能词不在词表内，需人工确认岗位要求：%s" % "、".join(unknown[:6]),
                         "kind": "warning", "keyword": "、".join(unknown[:6]),
                         "evidence": unknown_evidence})
    degree = extract_degree(text)
    if not degree:
        warnings.append({"id": "no_degree", "label": "学历要求未明确，投递前确认", "kind": "warning",
                         "keyword": "", "evidence": ""})
    if not salary.get("min_monthly") and not salary.get("negotiable"):
        warnings.append({"id": "no_salary_parsed", "label": "未能解析到薪资区间", "kind": "warning",
                         "keyword": "", "evidence": ""})
    company = _company_from(text, meta)
    if not company:
        warnings.append({"id": "no_company", "label": "未识别到公司名，需向招聘方确认主体全称", "kind": "warning",
                         "keyword": "", "evidence": ""})
    title = _title_from(text, meta)
    job = JobPosting(
        title=title,
        company=company,
        company_type=extract_company_type(text, meta),
        industry=compact(meta.get("industry", "")),
        location=extract_location(text, meta),
        salary_text=compact(meta.get("salary_text") or salary.get("raw", "")),
        salary=salary,
        degree_req=compact(meta.get("degree_req") or degree),
        major_req=compact(meta.get("major_req", "")),
        years_min=years_min,
        years_max=years_max,
        skills_required=required,
        skills_preferred=preferred,
        responsibilities=resp,
        requirements=req,
        benefits=[],
        job_type=compact(meta.get("job_type") or extract_job_type(text)),
        seniority=extract_seniority(text),
        source=compact(meta.get("source", "")),
        url=compact(meta.get("url", "")),
        posted_at=compact(meta.get("posted_at", "")),
        deadline=compact(meta.get("deadline", "")),
        warnings=warnings,
        red_flags=red_flags,
        raw_text=text,
        id=compact(meta.get("id", "")) or stable_id(company, title, text[:500]),
    )
    return job


def load_jobs(path):
    raw = load_json(path, None)
    if raw is None:
        raise ValueError("无法读取岗位文件：%s" % path)
    if isinstance(raw, dict):
        raw = raw.get("jobs", [raw])
    jobs = []
    for item in raw:
        if isinstance(item, str):
            jobs.append(parse_job(item))
        elif isinstance(item, dict):
            if item.get("raw_text") and not item.get("title"):
                jobs.append(parse_job(item["raw_text"], item))
            else:
                jobs.append(JobPosting.from_dict(item))
    return jobs


def requirement_keywords(job):
    parts = [job.title, job.major_req]
    parts.extend(job.skills_required)
    parts.extend(job.requirements)
    return find_skills(" ".join(str(x) for x in parts if x))


# LOGGING_AND_COMMENTS_DECISIONS
# parsing is pure; no logging. The "unknown stays empty" rule is intentional:
# filling guessed companies/locations would contaminate match and resume output.
