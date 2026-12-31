---
name: job-hunter
display_name: 求职军师
display_name_en: Job Hunter
description: End-to-end job hunting for campus, experienced and public-sector candidates. Verifiable search plans, explainable matching, evidence-graded employer checks, ATS-aware resumes, consent-based web-form plans with read-back verification, application tracking and calendar export, offer comparison, interview packs (including AI video interviews) and salary negotiation. Use when the user asks to find jobs, screen postings, vet an employer, tailor a resume, fill an application form, track applications, compare offers, or prepare for an interview.
description_zh: 覆盖校招、社招、实习与体制内的全流程求职技能：检索计划、岗位解析与可解释匹配、证据分级背调、按 JD 定制简历与求职信、逐项同意的网申填写计划与回读校验、投递看板与日历导出、offer 总包对比、求职时间线、AI 视频面与测评题库、谈薪话术。
description_en: "End-to-end job hunting for campus, experienced and public-sector candidates — verifiable search plans, explainable matching, evidence-graded employer checks, JD-tailored resumes, consent-based application plans with read-back verification, application tracking and calendar export, interview and assessment prep (including AI video interviews), offer comparison and salary negotiation."
examples_zh:
- "帮我按上海产品岗做一份 12 周求职计划，并列出每周要做的事"
- "把这两个 offer 按总包、现金占比和成长性做对比，告诉我签约前该问什么"
- "明天是 AI 视频面，帮我准备 60 秒自我介绍和三个追问"
examples_en:
- "Build me a 12-week job-search plan for product roles in Shanghai, with weekly actions."
- "Compare these two offers on total compensation, cash ratio, and growth, and list what to clarify before signing."
- "I have an AI video interview tomorrow. Prepare a 60-second introduction and three follow-up answers."
version: 1.1.0
author: Skill of Me
category: 09-OperationsHR
allowed-tools: Bash, Read, Write, WebSearch, WebFetch
user-invocable: true
license: MIT
---

# 求职军师 · Job Hunter

把求职做成一条可核验的流水线：**建档 → 搜岗 → 解析筛选 → 背调 → 定制简历 → 网申填写 → 跟踪与日历 → 面试 → 谈薪/offer 决策**。
引擎纯标准库、离线、确定性；联网检索与浏览器操作由宿主工具完成。

> 核心立场：**不虚构岗位与经历，不替用户做决定，不代点最终提交。**

## 一、什么时候用

- "帮我找上海的产品岗，校招/社招都看"
- "这份 JD 值不值得投？帮我匹配一下"
- "这家公司靠不靠谱，帮我背调"
- "按这个岗位改一版简历/求职信"
- "帮我填这个网申页面"
- "我投了哪些、该跟进谁了，导到日历里"
- "这两个 offer 怎么选，帮我按总包算一下"
- "明天 AI 视频面/笔试，帮我准备"

## 二、快速开始

```bash
# 在技能目录（含 SKILL.md）下执行
python scripts/selfcheck.py                 # 数据、版本、演示流程、MCP 工具数
python scripts/jobhunter_cli.py --help      # 全部 CLI 子命令
python scripts/jobhunter_cli.py init --demo --force
python scripts/jobhunter_cli.py match --jobs data/demo_jobs.json
python scripts/jobhunter_cli.py timeline --type campus --start 2026-12-01 --weeks 16
python scripts/jobhunter_cli.py offer --offers offers.json --json
python scripts/jobhunter_cli.py tracker export --ics --out calendar.ics
python scripts/mcp_server.py                # stdio MCP，23 个工具
```

零第三方依赖；Python ≥ 3.10。数据目录可用 `JOB_HUNTER_DATA_DIR` 覆盖，个人档案/看板默认在
`~/.job_hunter/`（可用 `JOB_HUNTER_HOME` 覆盖）。测试产物不要写进技能目录。

## 三、引擎能做什么

| 模块 | 能力 | 入口 |
|---|---|---|
| 档案 | 规范化、深合并、完整度、校验、年限计算（实习 50%） | `jobhunter/profile.py` |
| JD 解析 | 技能/学历/年限/薪资/地点/单位类型/风险信号，未知留空 | `jobhunter/jd.py` |
| 匹配 | 8 维加权 100 分、硬门槛、置信度、四档结论 | `jobhunter/matching.py` |
| 背调 | 12 维风险、事实/信号/评价分层、A–E、低覆盖 U 级、7 条一票否决 | `jobhunter/company.py` |
| 简历 | 中英简历、差距不写入、ATS 检查、HTML、求职信 | `jobhunter/resume.py` |
| 网申 | 46 个字段字典、平台识别、敏感字段同意、填写计划、回读校验 | `jobhunter/forms.py` |
| 看板 | 状态、下一步、到期跟进、沉默提醒、漏斗、CSV、ICS 日历 | `jobhunter/tracker.py` `jobhunter/calendar.py` |
| 面试 | 34 个岗位族、11 类轮次、61 题、STAR、谈薪、跟进、复盘 | `jobhunter/interview.py` |
| 检索 | 46 个平台、检索式、渠道清单、执行纪律 | `jobhunter/search.py` |
| 时间线 | 6 类求职节奏、日期化阶段、年度节点、每周固定动作 | `jobhunter/timeline.py` |
| Offer | 总包归一、现金占比、8 维加权、缺项不计分、覆盖率 | `jobhunter/offer.py` |
| 报告 | 档案快照、岗位表、岗位详情、背调摘要、周计划、完整简报 | `jobhunter/report.py` |

## 四、九步主流程与门禁

1. **定场景**：校招 / 社招 / 实习 / 体制内 / 兼职；确认用户当前进度。
2. **建档**：八块信息；完整度 <60% 时说明只能粗筛。
   - 门禁 A：姓名 + 联系方式 + 目标岗位 + 城市 + 期望薪资。
3. **搜岗**：`search_plan` + `timeline_plan` 生成检索式、平台入口与节奏，由宿主工具真实检索。
   - 门禁 B：每个岗位必须有可访问链接与原文，禁止凑数。
4. **筛选**：`parse_jd` / `match_jobs`，给档位、分数、置信度、硬伤、差距。
   - 门禁 C：用户确认 3–8 家短名单。
5. **背调**：`company_checklist` + `company_assess`；证据分级，未检出≠安全。
   - 门禁 D：用户决定继续或放弃。
6. **简历**：`resume_build`，只写真实经历；缺口列为差距。
   - 门禁 E：用户逐项确认事实与数字。
7. **网申**：`web_form_plan` → 用户逐项同意敏感字段 → 填写 → 页面回读 → `web_form_verify`。
   - 门禁 F：用户确认摘要；最终提交由用户本人点击。
8. **跟踪**：`tracker_add` / `tracker_update` / `tracker_list`；到期跟进，`calendar_export` 导出 ICS。
9. **面试与决策**：`interview_pack`（含 AI 视频面/测评）、`salary_plan`、`followup_text`、`debrief`、`offer_compare`。

## 五、MCP 工具（23 个）

`profile_get` `profile_update` `profile_validate` `search_plan` `timeline_plan` `parse_jd`
`match_jobs` `company_checklist` `company_assess` `resume_build` `web_form_plan`
`web_form_verify` `tracker_add` `tracker_update` `tracker_list` `calendar_export`
`interview_pack` `salary_plan` `offer_compare` `followup_text` `debrief` `report` `demo_profile`

所有工具返回 JSON；stdio 帧只走 stdout，日志走 stderr。工具错误以 `isError` 返回，不中断会话。

## 六、CLI 速查

```bash
python scripts/jobhunter_cli.py init --demo --kind campus --force
python scripts/jobhunter_cli.py profile show --json
python scripts/jobhunter_cli.py profile validate
python scripts/jobhunter_cli.py search --type experienced --channels
python scripts/jobhunter_cli.py timeline --type public_sector --start 2026-12-01 --deadline 2027-03-01
python scripts/jobhunter_cli.py parse-jd --file jd.txt --meta meta.json --out job.json
python scripts/jobhunter_cli.py match --jobs jobs.json --out match.json --detail
python scripts/jobhunter_cli.py company checklist --type private --company 某公司
python scripts/jobhunter_cli.py company assess --evidence evidence.json --out assess.json
python scripts/jobhunter_cli.py resume --jobs jobs.json --job-index 1 --out resume.md --html resume.html --cover --ats
python scripts/jobhunter_cli.py forms --fields fields.json --url https://x.mokahr.com/a --consent hukou --out plan.json
python scripts/jobhunter_cli.py verify-fill --plan plan.json --observed observed.json
python scripts/jobhunter_cli.py tracker add --jobs jobs.json --job-index 1 --status saved
python scripts/jobhunter_cli.py tracker due
python scripts/jobhunter_cli.py tracker export --ics --out calendar.ics
python scripts/jobhunter_cli.py offer --offers offers.json --out offer-compare.md
python scripts/jobhunter_cli.py interview pack --jobs jobs.json --stage ai_video --limit 12
python scripts/jobhunter_cli.py interview salary --jobs jobs.json --offer offer.json
python scripts/jobhunter_cli.py interview followup --kind interview_confirm --context ctx.json
python scripts/jobhunter_cli.py interview debrief --file notes.txt
python scripts/jobhunter_cli.py report --jobs jobs.json --board "" --out briefing.md
```

## 七、目录结构

```
job-hunter/（仓库根）
├── SKILL.md
├── _meta.json
├── jobhunter/            # 引擎（19 个模块，纯标准库）
├── data/                 # 词表、平台、背调、城市、ATS、题库、时间线、offer 口径、演示岗位
├── scripts/              # CLI / MCP / 自检 / 安装
├── references/           # 16 篇方法论与渠道手册
├── examples/             # 3 份虚构演示报告
├── tests/                # 单元与集成测试（技能上传包不含）
├── conftest.py
├── pytest.ini
└── requirements.txt
```

本仓库是可独立安装的 stand-alone 技能包：根目录另有 `README.md`（中英双语）、`assets/cover.png`（README 专用封面）、`LICENSE`（MIT）与 `tests/`。不含外层专家包的 Agent 定义、头像清单或构建脚本。

## 八、参考文档索引

| 文档 | 用途 |
|---|---|
| `references/00-workflow.md` | 全流程门禁与交付形态 |
| `references/01-job-sources-cn.md` | 国内招聘渠道与检索方法 |
| `references/02-job-sources-intl.md` | 外企、海外与英文求职 |
| `references/03-campus-recruiting.md` | 校招时间线、三方、应届身份 |
| `references/04-experienced-hiring.md` | 社招、猎头、离职与背调 |
| `references/05-public-sector.md` | 国考、省考、事业单位、军队文职、基层项目 |
| `references/06-resume-playbook.md` | 简历结构、量化、ATS、常见错误 |
| `references/07-application-forms.md` | 网申字段、平台差异、安全填写 |
| `references/08-background-check.md` | 背调维度、来源、证据分级 |
| `references/09-interview-playbook.md` | 面试轮次、STAR、群面、公考、外企 |
| `references/10-salary-negotiation.md` | 总包、谈薪脚本、offer 比较 |
| `references/11-scam-and-rights.md` | 招聘骗局、劳动权益、维权渠道 |
| `references/12-job-search-strategy.md` | 定位、漏斗、节奏、决策 |
| `references/13-data-and-sources.md` | 数据口径、限制与更新 |
| `references/14-ai-screening-and-ai-interview.md` | AI 初筛、ATS、异步视频面与测评 |
| `references/15-offer-and-onboarding.md` | offer 条款、背调授权、入职与试用期 |

## 九、边界与免责

- 本技能不保证任何岗位、面试、offer 或薪资结果。
- 岗位与公司信息来自用户提供的材料和宿主检索结果；引擎只做结构化、打分与生成。
- 背调结论只对已采集证据负责，"未检出"不等于"安全"；签约前以官方登记、书面 offer 与合同为准。
- 所有薪资数字只来自用户档案或用户提供的 offer；市场区间必须注明来源与样本量，不足 5 条不给区间。
- offer 评分只用于排序，覆盖率低于 60% 时明确提示结论不可靠。
- 涉及劳动仲裁、合同纠纷、竞业限制等法律问题，建议咨询当地劳动监察（12333）或执业律师。
- 遇到收费、押金、培训贷、扣证件、境外高薪无明确雇主等情形，立即停止并保留证据。

## 十、答案风格

- 先结论，后证据，再下一步。
- 每条建议可执行到"今天能做什么"。
- 给选项，不替用户选；给档位，不给裁决。
- 用户焦虑时先接住情绪，再拆小任务；不灌鸡汤，不制造恐慌。
