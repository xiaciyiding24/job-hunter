# 求职军师 · Job Hunter

<a id="top"></a>

![封面：求职军师 — Job Hunter](assets/cover.png)

> **中文** · 求职军师：九步求职流水线，从建档、搜岗、背调、简历、网申到面试、谈薪与 Offer 对比；23 个 MCP 工具、16 篇方法论，离线可跑
>
> **English** · Job Hunter: a nine-step job-search pipeline from profile, search and vetting to resumes, applications, interviews, offer comparison and negotiation; 23 MCP tools, 16 playbooks, offline

**Start here / 从这里开始** · [⚡ Quickstart / 30 秒上手](#quickstart) · [English](#english) · [Download ZIP / 下载](https://github.com/xiaciyiding24/job-hunter/releases/latest/download/job-hunter.zip) · [All 29 Skills / 全部合集](https://github.com/xiaciyiding24/xiaciyiding24)

**中文** · [⚡ 30 秒上手](#quickstart) · [English ↓](#english) · [完整流程 ↓](#workflow) · [下载 ZIP](https://github.com/xiaciyiding24/job-hunter/releases/latest/download/job-hunter.zip)

<a id="quickstart"></a>
## ⚡ 30 秒上手 · 30-second quickstart

**让 Agent 自己装（推荐）**：把仓库链接发给支持 `SKILL.md` 的 Agent（Claude Code / Codex / WorkBuddy 等），然后直接说：

> 帮我安装这个 Skill：https://github.com/xiaciyiding24/job-hunter 。请先读 SKILL.md，运行 `python scripts/selfcheck.py`，再按 README 的演示命令创建演示档案并试跑匹配（`python scripts/jobhunter_cli.py init --demo --force --profile .demo/profile.json`、`python scripts/jobhunter_cli.py match --profile .demo/profile.json --jobs data/demo_jobs.json --detail`）。然后用中文解释最高分的「示例云科技（上海）有限公司 · 高级产品经理（B 端）」为什么是 90 分、我下一步该做什么。

**Install with your agent** — send the repo URL to a `SKILL.md`-compatible agent and say:

> Install this skill: https://github.com/xiaciyiding24/job-hunter . Read SKILL.md, run `python scripts/selfcheck.py`, then create the demo profile and try the matcher following the README quickstart (`python scripts/jobhunter_cli.py init --demo --force --profile .demo/profile.json` and `python scripts/jobhunter_cli.py match --profile .demo/profile.json --jobs data/demo_jobs.json --detail`). Explain why the top result, “示例云科技（上海）有限公司 · 高级产品经理（B 端）”, scores 90 and what I should do next.

[![Download ZIP](https://img.shields.io/badge/Download_ZIP-2ea44f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/xiaciyiding24/job-hunter/releases/latest/download/job-hunter.zip) [![All_29_Skills](https://img.shields.io/badge/All_29_Skills-0969da?style=for-the-badge&logo=github&logoColor=white)](https://github.com/xiaciyiding24/xiaciyiding24)

⭐ [喜欢就点个 Star / Star this repo](https://github.com/xiaciyiding24/job-hunter/stargazers) — 你的 Star 会帮助更多人发现这个 Skill。/ Your star helps more people discover it.

**手动安装**：下载仓库或 Release ZIP 后，在仓库根目录执行。运行时零第三方依赖，**不需要 pip install**：

```bash
# 一条命令安装（推荐，自动识别 SKILL.md）/ one-command install via skills CLI
npx skills@latest add xiaciyiding24/job-hunter
# 或者 / or clone the repo
git clone https://github.com/xiaciyiding24/job-hunter.git
cd job-hunter

# 1) 离线自检：版本链、数据计数、23 个 MCP 工具与完整演示流程
python scripts/selfcheck.py

# 2) 第一件事：用 6 条虚构演示岗位试跑 8 维可解释匹配
python scripts/jobhunter_cli.py init --demo --force --profile .demo/profile.json
python scripts/jobhunter_cli.py match --profile .demo/profile.json --jobs data/demo_jobs.json --detail
```

**环境 / Requires**：Python ≥ 3.10 · 纯标准库，运行时零第三方依赖（`requirements.txt` 不含待装包；只有跑测试时可选 `pytest`）· 支持 Windows / macOS / Linux · 引擎离线：不联网、不调用 LLM，搜岗、读网页与填表由宿主的检索 / 浏览器工具完成 · 档案、看板等默认写入 `~/.job_hunter/`（`JOB_HUNTER_HOME` 可改），内置数据目录可用 `JOB_HUNTER_DATA_DIR` 覆盖 · 演示数据全部虚构。

**完整说明 / Docs ↓** [English](#english) · [九步流程](#workflow) · [完整能力](#capabilities) · [回到顶部 / Top ↑](#top)

---

<a id="what"></a>
## 它是什么

**求职军师（Job Hunter）是一个独立的求职技能引擎。** 这个仓库只包含技能本体：`SKILL.md` 是 Agent 入口；`jobhunter/` 是 19 个纯标准库引擎模块；`scripts/` 是 CLI、stdio MCP、自检与安装助手；`data/` 是 9 个 JSON 数据文件；`references/` 是 16 篇方法论与渠道手册；`examples/` 是 3 份虚构演示报告。它不包含外层专家包的 Agent 定义、头像或市场清单。

**当前版本 v1.1.0（2026-12-01）**。核心立场：**不虚构岗位与经历，不替用户做决定，不代点最终提交。**

它不替你「海投」，而是把求职拆成可核验的流水线：先建档，再搜岗排期，逐条筛选，背调，定制材料，逐字段填表，跟踪并导到日历，准备面试，最后比较 offer 与谈薪。每个判断都带可复查的依据：匹配有 8 维拆解与置信度，背调有证据分级与覆盖度，offer 有总包口径与覆盖率。

## 什么时候用

- 「帮我找上海 / 杭州的产品岗，校招、社招都看看」→ 检索计划、渠道清单与日期化时间线；
- 「这份 JD 值不值得投？」→ 解析 + 可解释匹配 + 差距；
- 「这家公司靠不靠谱？」→ 背调清单、证据评估与面试反问；
- 「按这个岗位改一版简历 / 求职信」→ 中英文简历、HTML、求职信、ATS 自查；
- 「帮我填这个网申页面」→ 字段计划、敏感字段授权、回读校验（最终提交你自己点）；
- 「我投了哪些、该跟进谁了？」→ 投递看板、到期提醒、CSV、`.ics`；
- 「明天 AI 视频面 / 笔试，帮我准备」→ 题包、STAR、谈薪、跟进、复盘；
- 「这两个 offer 怎么选」→ 总包归一、现金占比与 8 维比较。

<a id="workflow"></a>
## 九步流程与六道门禁

| # | 步骤 | 做什么 | 门禁 |
|---|---|---|---|
| 1 | 定场景 | 校招 / 社招 / 实习 / 体制内 / 兼职 / 自由职业；确认当前进度 | — |
| 2 | 建档 | 八块信息；完整度 < 60% 时说明只能粗筛 | **A**：姓名 + 联系方式 + 目标岗位 + 城市 + 期望薪资 |
| 3 | 搜岗 | `search_plan` + `timeline_plan` 给出检索式、平台入口与节奏；宿主工具负责真实检索 | **B**：每个岗位必须有可访问链接与原文，禁止凑数 |
| 4 | 筛选 | `parse_jd` / `match_jobs` 给出档位、分数、置信度、硬伤、差距 | **C**：用户确认 3–8 家短名单 |
| 5 | 背调 | `company_checklist` + `company_assess`，证据分级；未检出 ≠ 安全 | **D**：用户决定继续或放弃 |
| 6 | 简历 | `resume_build` 只写真实经历；缺口列为差距 | **E**：用户逐项确认事实与数字 |
| 7 | 网申 | `web_form_plan` → 用户逐项同意敏感字段 → 填写 → 页面回读 → `web_form_verify` | **F**：用户确认摘要；最终提交由用户本人点击 |
| 8 | 跟踪 | `tracker_add` / `tracker_update` / `tracker_list`；到期跟进；`calendar_export` 导出 ICS | — |
| 9 | 面试与决策 | `interview_pack`（含 AI 视频面 / 测评）、`salary_plan`、`followup_text`、`debrief`、`offer_compare` | — |

完整门禁与交付形态见 [00-workflow.md](references/00-workflow.md)。

<a id="capabilities"></a>
## 能做什么

| 模块 | 能力 |
|---|---|
| 档案 | 规范化、深合并、完整度、校验、年限计算（实习 50%） |
| JD 解析 | 技能 / 学历 / 年限 / 薪资 / 地点 / 单位类型 / 风险信号；未知留空 |
| 匹配 | 8 维加权 100 分、硬门槛、置信度、四档结论：优先投递 / 可以投递 / 谨慎投递 / 不建议 |
| 背调 | 12 维风险、事实 / 信号 / 评价分层、A–E、低覆盖 U 级、7 条一票否决 |
| 简历 | 中英文简历、差距不写入、ATS 检查、HTML、求职信 |
| 网申 | 46 个字段字典、18 个平台识别、15 个敏感字段逐项同意、填写计划、回读校验 |
| 看板 | 状态、下一步、到期跟进、沉默提醒、漏斗、CSV、ICS 日历 |
| 面试 | 34 个岗位族、11 类轮次、61 题、9 类谈薪话术、6 类跟进模板、复盘 |
| 检索 | 46 个平台、检索式、渠道清单、执行纪律 |
| 时间线 | 6 类求职节奏、日期化阶段、年度节点、每周固定动作 |
| Offer | 总包归一（首年 / 长期）、现金占比、8 维加权、缺项不计分、覆盖率 |
| 报告 | 档案快照、岗位表、岗位详情、背调摘要、周计划、投递清单、完整简报 |

**8 维匹配权重**（合计 100）：技能 30 · 经验 20 · 学历 10 · 地点 10 · 薪资 10 · 偏好 8 · 语言/证书 6 · 方向 6。置信度 = 岗位信息完整度 55% + 画像完整度 45%；低于 55 时先补信息。

**内置数据（9 个 JSON，`scripts/selfcheck.py` 逐一核对）**：200 个技能 / 34 个岗位族；46 个招聘与核验平台；160 个城市；12 个背调维度 / 14 类主体 / 7 条一票否决；46 个网申字段 / 15 个敏感字段 / 18 个平台；61 道面试题 / 11 类轮次 / 9 类谈薪话术；6 类求职时间线；offer 的 8 个评分维度；6 条虚构演示岗位。`examples/` 另有三份虚构演示报告：社招产品经理、校招数据分析、体制内应届生。

<a id="install"></a>
## 安装与依赖

- **Python ≥ 3.10**，运行时只用标准库；`requirements.txt` 没有任何运行期依赖，`pytest ≥ 8` 仅为测试可选。
- 仓库本身就是技能目录：`git clone` 或解压 Release ZIP 即可，不需要 `pip install`，也不需要构建。把它放到 Agent 能读到 `SKILL.md` 的位置即可使用。
- 复制到已有技能目录：`python scripts/install.py --copy-to "<你的技能目录>"`（可加 `--force`）；`python scripts/install.py --check` 运行自检；`python scripts/install.py --print-mcp-config` 输出 MCP 客户端配置。
- 引擎不联网：需要实时信息的检索、页面读取、网申填写交给宿主的搜索 / 浏览器工具；本技能负责计划、结构化、打分与校验。

<a id="commands"></a>
## 用起来：CLI 与 MCP

**宿主 Agent** 读 `SKILL.md`，按九步流程推进，并在每道门禁停下来要你确认。**CLI** 共 15 个子命令：`init`、`profile`、`search`、`parse-jd`、`match`、`company`、`resume`、`forms`、`verify-fill`、`tracker`、`interview`、`report`、`offer`、`timeline`、`demo`；`python scripts/jobhunter_cli.py --help` 看总览，任意子命令加 `--help` 看参数。

```bash
# 档案校验 / 检索计划 / 时间线 / 解析一条 JD
python scripts/jobhunter_cli.py profile validate --profile .demo/profile.json
python scripts/jobhunter_cli.py search --profile .demo/profile.json --type experienced --channels
python scripts/jobhunter_cli.py timeline --type campus --start 2026-12-01 --weeks 16
python scripts/jobhunter_cli.py parse-jd --file jd.txt --meta meta.json --out job.json

# 背调：先列清单，再按证据评估
python scripts/jobhunter_cli.py company checklist --type private --company 某公司
python scripts/jobhunter_cli.py company assess --evidence evidence.json --out assess.json

# 简历 / 网申填写计划 / 回读校验
python scripts/jobhunter_cli.py resume --profile .demo/profile.json --jobs data/demo_jobs.json --job-index 1 --out resume.md --html resume.html --cover --ats
python scripts/jobhunter_cli.py forms --fields fields.json --url https://example.com/apply --consent hukou --out plan.json
python scripts/jobhunter_cli.py verify-fill --plan plan.json --observed observed.json

# 投递看板、CSV 与 ICS 日历
python scripts/jobhunter_cli.py tracker add --jobs data/demo_jobs.json --job-index 1 --status saved
python scripts/jobhunter_cli.py tracker due
python scripts/jobhunter_cli.py tracker export --out board.csv
python scripts/jobhunter_cli.py tracker export --ics --out calendar.ics

# 面试题包 / 谈薪 / 跟进 / 复盘 / offer 对比 / 完整简报
python scripts/jobhunter_cli.py interview pack --jobs data/demo_jobs.json --stage ai_video --limit 12
python scripts/jobhunter_cli.py interview salary --jobs data/demo_jobs.json --offer offer.json
python scripts/jobhunter_cli.py interview followup --kind interview_confirm --context ctx.json
python scripts/jobhunter_cli.py interview debrief --file notes.txt
python scripts/jobhunter_cli.py offer --offers offers.json --out offer-compare.md
python scripts/jobhunter_cli.py report --jobs data/demo_jobs.json --out briefing.md
```

> 上面是模板命令：`jd.txt`、`fields.json`、`evidence.json`、`offers.json` 等是你提供的输入文件；省略 `--profile` / `--board` 时，默认读写 `~/.job_hunter/` 下的档案与看板。先用 `.demo/profile.json` 跑通演示，再换成真实材料。

### MCP（23 个工具）

`python scripts/mcp_server.py` 启动 stdio MCP 服务（按行分隔的 JSON-RPC 2.0）。23 个工具：

`profile_get` · `profile_update` · `profile_validate` · `search_plan` · `timeline_plan` · `parse_jd` · `match_jobs` · `company_checklist` · `company_assess` · `resume_build` · `web_form_plan` · `web_form_verify` · `tracker_add` · `tracker_update` · `tracker_list` · `calendar_export` · `interview_pack` · `salary_plan` · `offer_compare` · `followup_text` · `debrief` · `report` · `demo_profile`

所有工具返回 JSON；stdio 帧只走 stdout，日志走 stderr；工具错误以 `isError` 返回，不中断会话。要接进 MCP 客户端，运行 `python scripts/install.py --print-mcp-config`，把打印出的 JSON 贴过去即可（里面使用当前 Python 解释器与绝对路径）。

<a id="outputs"></a>
## 产出什么

- **终端 / JSON**：筛选表、评分拆解、背调摘要、题包、offer 对比等以 Markdown 打印；加 `--json` 输出结构化 JSON（也是 MCP 的返回格式）。
- **文件**：`--out` 保存报告（如 `briefing.md`、`offer-compare.md`）；`resume` 可出 `resume.md`、`resume.html` 和求职信；`--ats` 给关键词覆盖、结构、量化与清晰度自查。
- **本地状态**：投递看板（状态、下一步、到期跟进、沉默提醒、漏斗统计），可导出 CSV 与 `.ics` 标准日历（全天事件，不发送通知也不自动建提醒）。
- **简报类型**：档案快照、岗位表、岗位详情、背调摘要、周计划、投递检查清单与完整简报（`jobhunter/report.py`）。
- **演示报告**：[01 社招产品经理](examples/01-experienced-product-manager.md) · [02 校招数据分析](examples/02-campus-data-analyst.md) · [03 体制内应届生](examples/03-public-sector-graduate.md) —— 人物、公司、薪资与证据均为虚构，只展示交付形态。

<a id="configuration"></a>
## 配置与本地数据

| 环境变量 | 默认 | 作用 |
|---|---|---|
| `JOB_HUNTER_HOME` | `~/.job_hunter/` | 本地状态：`profile.json`（档案）、`applications.json`（投递看板），默认日历 `job-hunter.ics` |
| `JOB_HUNTER_DATA_DIR` | 仓库内 `data/` | 覆盖词表、平台、题库、时间线等内置数据目录 |

- **全部本地**：引擎不联网、不调用 LLM、不上传、不埋点。检索、打开网页与浏览器填表由宿主工具完成，登录与浏览器状态由用户自己掌握。
- **敏感字段**：网申字典里的 15 类敏感字段默认留空，用 `--consent <字段>` 逐项授权后才进入填写计划；不保存密码、验证码、银行卡信息。验证码、短信码、人脸识别、电子签名、背调授权一律暂停交还给用户。
- **回读**：填完后用 `web_form_verify` 对照页面回读值逐项校验；**最终提交只能由用户本人点击。**
- **删除**：删除 `JOB_HUNTER_HOME` 目录即可（先导出 CSV 备份）。想隔离演示数据，用 `.demo/profile.json` 这类显式路径，不要覆盖真实档案。
- **演示数据**：全部虚构，公司名以「示例」开头，链接为 `example.com`；不代表真实招聘。

## 自检与测试

```bash
python scripts/selfcheck.py     # 离线：版本链、数据计数、23 个 MCP 工具、完整演示流程
python tests/runtests.py -v      # 全量单元 / 集成测试，不装 pytest 也能跑
python -m pytest -q               # 已装 pytest 时可选
```

自检不联网，只写临时目录；数据口径、限制与更新流程见 [13-data-and-sources.md](references/13-data-and-sources.md)。

<a id="boundaries"></a>
## 边界与免责

- **离线引擎**：不实时搜岗、不打开网页、不自动提交，也不绕过验证码 / 频率限制；这些由宿主工具和用户完成。平台页面会改版，检索模板与时间线只给节奏，以官网、官方公告为准。
- **不保证结果**：不保证任何岗位、面试、offer 或薪资；所有岗位、公司与薪资信息来自用户提供的材料和宿主检索结果，引擎只做结构化、打分与生成。
- **背调只对证据负责**：「未检出」不等于「安全」；数据覆盖 < 30% 给 U 级，A/B 且覆盖 < 50% 降 C 级，一票否决直接 E 级。签约前以官方登记、书面 offer 与合同为准。
- **数字不编造**：薪资数字只来自用户档案或用户提供的 offer；市场区间必须注明来源与样本量，不足 5 条不给区间。offer 评分只用于排序，覆盖率 < 60% 时明确提示结论不可靠。
- **法律边界**：涉及劳动仲裁、合同纠纷、竞业限制等问题，建议咨询当地劳动监察（12333）或执业律师。
- **安全**：遇收费、押金、培训贷、扣证件、境外高薪无明确雇主等情形，立即停止并保留证据。

## 版本

**v1.1.0（2026-12-01）**：新增 offer 对比（总包归一、现金占比、8 维评分与覆盖率）、6 类求职时间线与 ICS 日历导出、AI 视频面与在线测评轮次、背调「薪酬兑现」「用工形式」维度与「付费内推」一票否决，并扩充题库、平台、技能词表与城市数据。数字口径与更新流程见 [13-data-and-sources.md](references/13-data-and-sources.md)。

## 参考文档（16 篇）

[00 工作流](references/00-workflow.md) · [01 国内渠道](references/01-job-sources-cn.md) · [02 外企与海外](references/02-job-sources-intl.md) · [03 校招](references/03-campus-recruiting.md) · [04 社招](references/04-experienced-hiring.md) · [05 体制内](references/05-public-sector.md) · [06 简历](references/06-resume-playbook.md) · [07 网申](references/07-application-forms.md) · [08 背调](references/08-background-check.md) · [09 面试](references/09-interview-playbook.md) · [10 谈薪](references/10-salary-negotiation.md) · [11 骗局与权益](references/11-scam-and-rights.md) · [12 求职策略](references/12-job-search-strategy.md) · [13 数据口径](references/13-data-and-sources.md) · [14 AI 筛选与 AI 面试](references/14-ai-screening-and-ai-interview.md) · [15 Offer 与入职](references/15-offer-and-onboarding.md)

---

<a id="english"></a>
## English

**Job Hunter is an offline, deterministic job-search skill for campus, experienced and public-sector candidates.** It turns a job search into a documented pipeline: a fact-only profile, verifiable search plans and dated timelines, explainable matching, evidence-graded employer checks, tailored resumes, consent-based form filling, tracking, interview preparation and offer comparison. It never invents a job or a line of your experience; you decide, and you click submit.

### Who it is for

- **Campus, internship and public-sector candidates** following a recruiting calendar, with dated timelines for each cycle.
- **Experienced candidates** screening roles across cities, platforms and role families, or comparing offers before negotiating.
- **Anyone wanting a second pass on an employer** before signing: 12 risk dimensions, 14 employer types, evidence grades and seven veto signals.
- **Agent builders** can point a `SKILL.md`-capable agent at this repository or wire the 23 stdio MCP tools into a host.

### What it does

- **Nine-step workflow with six gates.** Set the scenario; build the profile (Gate A: name, contact, target role, city, salary). Generate search queries and a dated timeline (Gate B: real links and original text). Parse and match (Gate C: you confirm a 3–8-employer shortlist). Check the employer (Gate D). Tailor the resume (Gate E: confirm every fact). Plan the web form (Gate F: confirm sensitive fields and the summary; you click submit). Then track applications, prepare interviews, and compare offers or plan a salary talk.
- **Explainable matching.** `match_jobs` scores a job on eight weighted dimensions — skills 30, experience 20, education 10, location 10, salary 10, preference 8, language/certificates 6, direction 6 — out of 100, and returns a tier (优先投递 / 可以投递 / 谨慎投递 / 不建议), hard blockers, gaps and confidence. Confidence combines job-information completeness (55%) and profile completeness (45%); below 55, fill the gaps before deciding.
- **Evidence-graded employer checks.** 12 risk dimensions, 14 employer types, A–E grades plus U for insufficient evidence, and seven one-vote veto signals: fees, deposits or withheld identity documents; training loans; pyramid schemes; overseas high-pay offers with no clear employer; an unverifiable hiring entity; a judgment debtor; and paid referrals or guaranteed offers. Evidence coverage below 30% yields U. “Not found” is recorded as unknown, never as safe.
- **Application material.** Chinese/English resume builder, cover letter, Markdown and HTML output, and an ATS check. Gaps are listed separately and never written into the resume as experience.
- **Consent-based web forms.** A 46-field dictionary where 15 sensitive fields stay blank until you explicitly consent (`--consent`). A fill plan is compared with what the page actually contains (`web_form_verify`), and the final submit is yours.
- **Tracking and calendar.** Application states, next actions, due follow-ups, silence reminders, funnel statistics, CSV export and a standard `.ics` calendar for interviews and follow-up tasks (all-day events; no notifications are sent).
- **Interview and offer coaching.** 61 questions, 11 round types (including AI video interviews and online assessments), STAR outlines, salary scripts, follow-up messages and debriefs. Compare offers on first-year total compensation, ongoing total, cash ratio and eight weighted dimensions; missing values are not scored, and coverage below 60% is flagged.
- **Reference library and data.** 16 reference guides, three fictional end-to-end examples, 200 skill entries, 34 role families, 46 platforms, 160 cities and 18 ATS platforms.

### Quick start

Requires Python 3.10 or newer. No third-party packages are needed. From the repository root:

```bash
python scripts/selfcheck.py
python scripts/jobhunter_cli.py init --demo --force --profile .demo/profile.json
python scripts/jobhunter_cli.py match --profile .demo/profile.json --jobs data/demo_jobs.json --detail
python scripts/jobhunter_cli.py timeline --type campus --start 2026-12-01 --weeks 16
```

All demo employers are fictional. To use the skill with an agent, point it at `SKILL.md`; `--help` lists all 15 CLI subcommands. For MCP, run `python scripts/install.py --print-mcp-config`; the stdio JSON-RPC server (`python scripts/mcp_server.py`) exposes 23 tools. Run the test suite with `python tests/runtests.py -v` (no pytest needed). For a real profile, run `python scripts/jobhunter_cli.py init` without `--demo`.

### Configuration and data boundaries

The engine never touches the network or calls a model: search, page reading and browser filling are done by the host agent’s tools. Profile and application board live under `~/.job_hunter/` by default; set `JOB_HUNTER_HOME` to move them and `JOB_HUNTER_DATA_DIR` to override built-in data. Delete the home directory to remove local data (export the CSV first).

Sensitive fields stay blank until you consent field by field. Never enter passwords, verification codes or bank-card details — the workflow pauses for you at CAPTCHA, SMS codes, face verification, e-signatures and background-check authorisation. Salary and offer numbers come only from your profile or the offers you supply; market ranges need a cited sample of at least five. For employment disputes, consult a local labour authority (12333 in China) or a lawyer; nothing here is legal advice.

### Limitations

- The engine does not search the web, open pages or submit forms; it produces plans, scores and documents. The host must retrieve real postings and original text.
- A background-check conclusion covers only the evidence supplied. “Not detected” is not “safe”; confirm registration, the written offer and the contract with official sources.
- Platform entries, timelines and question banks are templates, not official notices; check the official page for dates and requirements.
- Low confidence (below 55), low evidence coverage (below 30% → U) and low offer coverage (below 60%) are reported rather than hidden; English and other non-Chinese parsing is weaker, so check the original text.
- No job, interview, offer or salary outcome is guaranteed; offer scores rank options rather than decide for you.

<p align="right"><sub><a href="#top">↑ 中文 / Back to top</a></sub></p>

---



## 使用边界 / Usage boundaries

- **中文**：请先阅读 `SKILL.md` 与仓库内的 `references/`；核验输入、来源、假设与输出，再用于实际决策。涉及外部发送、提交、付款、投资或隐私数据时，最终操作由用户确认。
- **English**: Read `SKILL.md` and the repository references first. Verify inputs, sources, assumptions and outputs before acting. For external messages, submissions, payments, investments or private data, the user should make the final decision.

## License / 许可

MIT License © 2026 xiaciyiding24 · 可自由使用、复制、修改、合并、发布、分发、再许可及销售，须保留版权与许可声明。见 [LICENSE](LICENSE)。

<p align="right"><sub><a href="#top">↑ 中文 / Back to top</a></sub></p>
