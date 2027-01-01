# 门 2 记录：行 1 M0 骨架（委托专家评审）

日期：2027-01-01 ｜ 行：#1（AC-M0-1..4）｜ 机器初审：PASS 第 2 次（run autopilot-20270101-115455；verdict=docs/phases/phase_01_verdict.md 正文 PASS 4/4，runner 记 FAIL 系 AC 编号解析伪影——harness AC_ID_RE 已修复并于 run 131747 起生效）
委托依据（授权 --note 用户原话）：「委托专家评审连续推进」「每行初审后 push」
评审态：HEAD 1f07478（M0 骨架自根提交 8e67f0f 零改动，R-B 亲证 `git diff 8e67f0f..HEAD` 于 AC-M0-3/4 四件核心物零输出）。

## 1. 自验重跑读数（主会话，追认前）

| 检查 | 结果 | 读数 |
|---|---|---|
| gate（scripts/gate.py） | ruff+mypy 绿 / pytest 撞环境抖动 | 门禁抖动族（AV/临时树锁，见 §4 环境注）1 failed/320 passed，失败签名 test_f01_resume（同 flaky 台账第 4 行族）；同树 20 分钟前手动全绿（315 passed）——**非 M0 断言失败**，M0 核心哨兵定向复跑全绿 |
| AC-M0-4 哨兵定向 | passed | tests/test_zero_deps.py + tests/test_version.py → 2 passed |
| CI 双平台（AC-M0-2） | passed | run 53084212858 + 53084998602 gate windows+ubuntu success（R-B 亲调 gh 实证非读归档）；证据 tmp/ci-legs-m2a/ |

## 2. 评审位构成与减做声明

M0=声明性骨架包（低风险），阶段笔记 §3 原有「独立评审位减做」裁定；本次委托门 2 取 **2 名独立只读专家**（R-B 规格符合性与测试有效性 + R-C 红线与治理文档），R-A 深度代码安全评审省做——理由：M0 无运行时业务逻辑面（唯一可执行物 gate.py 22 行），代码安全面已由行 2 门 2 的 R-A 对内核全量覆盖。减做显式声明，不静默。

## 3. 主会话逐条复核

- 两位专家独立发现并交叉印证 README.md:9 vs :27 状态自相矛盾 + AC-M0-2 计费措辞过期（都属实，主会话亲读核验）；R-B 发现 THIRD_PARTY.md:13 引用「规格 §4.4」悬空（主会话亲核：规格无 §4.4 节，属实）。
- 处置：上述文档滞后批 + R-C 发现 4（ADR-0003 NOTICE 陈述与实物漂移）/5（CI pinning 状态未记录）/6（docs/tasks 未入文档地图）→ **文档回填批，列行 4（M3）承接清单**（与行 2 门 2 的文档批合并）；零阻断项。
- R-B 观察 5（零依赖哨兵扫描面仅根命名空间，在 HEAD 不再覆盖子模块）——CI 的 `pip install -e .[dev]`+gate 全量进程内导入构成事实兜底；哨兵扩面列 M3 承接（顺手项）。
- 无一发现涉密钥/依赖红线/授权边界；两位专家收尾两行如实。

## 4. 环境注（非本行缺陷，如实记录）

评审窗口内 Windows 本机抖动族高发（Defender 实时防护对 pytest 临时树 sqlite 文件间歇锁）：行 3 rw7 已按升级判据 blocked_on 待用户运维面裁定（AV 排除清单/环境隔离，菜单=验收包 #8⑭/台账第 4 行）；本行 AC 断言本体不受影响（哨兵/版本/CI 腿全绿，M0 面零 flaky 记录）。

## 5. 追认

`ratify --rows 1 --via "委托专家评审:docs/phases/phase_01_gate_review.md" --confirm`（本记录提交后执行）。

---

## 附录 A：R-B 评审报告（逐字）

评审完毕，证据链闭合。以下为独立评审报告（R-B：规格符合性与测试有效性）。

---

# M0 里程碑独立评审报告（HEAD=1f07478，分支 main，41 commits）

## 一、逐 AC 结论表

| AC | 验证方式 | 独立复核结果 | 判定 |
|---|---|---|---|
| AC-M0-1 仓库+三目录骨架 | `git rev-parse`/`ls`/根提交检查 | HEAD 可解析、分支 main、remote=github.com/fengjunhuii/mloop；src/mloop、tests/、.github/workflows/ci.yml 三者在位；根提交 8e67f0f 含全部 18 件 M0 骨架文件，与 verdict 叙述一致 | **相符** |
| AC-M0-2 CI 双平台 pytest+ruff+mypy | 亲自 `gh run view 53084212858`（非读归档）：gate (windows-latest)=success、gate (ubuntu-latest)=success、headSha=601d401、总 conclusion=failure（仅 g3-timing 腿）；另核 run 53084998602 三 job 全 success；ci.yml gate 作业矩阵 [windows-latest, ubuntu-latest] 跑 `python scripts/gate.py`（=pytest+ruff+mypy）；gate.py 在 601d401..HEAD **字节一致**，本地==CI 同一命令逐字核实 | 两 gate 腿绿属实；绿证据树为 M2 期树而非 M0 根树（verdict 盲区已披露，D-13+ROADMAP 行 1「人解除」兜底，缓解措施已实证） | **相符**（含已披露时点偏差） |
| AC-M0-3 THIRD_PARTY.md+LICENSE+三 ADR | ls+读全文+grep | THIRD_PARTY.md 在位（16 行登记表）；LICENSE 为 Apache-2.0 全文 202 行（`grep -ci apache`=6 行命中，**与 verdict「6 处」逐字吻合**）；三篇 ADR 均为实文（标题+日期+状态+决策人+背景+决定+备选+代价回滚） | **相符** |
| AC-M0-4 运行时零第三方 | 读 pyproject+亲跑测试+变异模拟 | pyproject.toml:11 `dependencies = []`；**全历史唯一一次**出现依赖行即空列表（`git log --all -p` 核实）；亲跑 `pytest tests/test_zero_deps.py tests/test_version.py` → **2 passed**（只读模式，禁字节码+禁 cache）；正向变异模拟：同过滤代码下 `import pytest` → 列出 ~100 个第三方模块 → 断言必然红，**非空转** | **相符** |

**§8.2 D-1..D-13 抽核**：D-1（仓库位置/独立 git 仓）与 D-13（Windows 单平台验收口径、CI 双平台矩阵绿判定）经实地核实成立；其余 D 项均在案登记（含确认人与日期）。

**一致性（范围第 4 项）**：pyproject `dependencies=[]` ↔ test_zero_deps 断言同源 ✓；gate.py 入口（`python scripts/gate.py`）↔ ci.yml 步骤逐字同一 ✓；README 门禁指引与 gate.py 一致 ✓；docs/README.md 文档地图逐项核对（specs/prd/research/adr/plan/phases 均在位，api_contract.md 确未建且如实标注、tmp/prd-parts 确已 tracked）✓——唯 README.md 里程碑状态行有滞后（见发现 1/2）。

## 二、发现清单（8 条，均为非阻断）

1. 【低】【README.md:9】【状态行"M0-M1 accepted"与同文件 27 行"M0 ⏳"及 ROADMAP 行 1 ⏳（待机器重验+人追认）自相矛盾——M0 追认尚未完成，本次评审即该门】【已证实】
2. 【低】【README.md:27】【"AC-M0-2 CI leg blocked on GitHub billing"滞后于事实：计费阻塞已解除、CI 双平台实跑绿（phase_00 §2/verdict AC-2/D-13/gh 实证四方一致）】【已证实】
3. 【低】【THIRD_PARTY.md:13】【引用"docs/specs/mloop.md §4.4"为悬空引用：规格 §4 仅 4.1/4.2，无 4.4 节】【已证实】
4. 【低】【THIRD_PARTY.md】【全文无"Apache"字样，与 phase_00 §2“（Apache-2.0 登记）”措辞不严丝合缝；License 实质由 LICENSE 全文+ADR-0003 承载，AC-M0-3 本体不受影响】【已证实】
5. 【低】【tests/test_zero_deps.py:8-14】【哨兵面=仅 `import mloop` 根命名空间（__init__ 仅 __version__，零子模块导入）；M0 时点=全包表面故充分，但在 HEAD（src/ 已有 M2/M3 全部模块）不再覆盖子模块 import 面。缓解=CI `pip install -e ".[dev]"`（dependencies=[] → 未声明第三方 import 在 CI 必 ModuleNotFoundError）+gate 全量 pytest 进程内导入全部模块；AC-G-1 每里程碑复跑同源。建议后续里程碑将哨兵扫描面扩至全子模块】【已证实】
6. 【低】【tests/test_zero_deps.py:25】【本地绿依赖全新 env 隔离：继承宿主环境跑同一过滤会列出 pywin32_bootstrap/_distutils_hack/__editable__ finder 等 5 项宿主 .pth 污染（已复现）；fresh env 下这些引导静默失败属测量正确性而非侥幸，CI 干净环境无此依赖。属测试设计取舍，非缺陷】【已证实】
7. 【低】【tmp/ci-legs-m2a/run-53084212858-summary.md / phase_01_verdict.md:35】【CI 绿证据时点偏差：run 53084212858 headSha=601d401（M2 期树）非 M0 根树，M0 根树因计费从未实跑 CI——verdict 盲区已如实披露，按 D-13+人解除记录接受；缓解已独立核实（gate.py 三树一致、ci.yml gate 作业一致）】【已证实（有裁定兜底）】
8. 【信息】【工作树】【存在 1 个未跟踪文件 docs/phases/autopilot-20270101-131747-handoff.md（今日 13:17 行 3 后续 run 产物），不影响 M0 判定；HEAD 提交的 plan 回填已引用该 run】【已证实】

## 三、verdict 抽查结果（抽 3 条，均亲自打开核对）

- **AC-2 证据条**：`gh run view 53084212858` 实查——gate (windows-latest) success + gate (ubuntu-latest) success、headSha=601d401、总 failure 仅 g3-timing 腿，与 verdict 措辞**逐项吻合**；归档 summary 与远端实况一致。
- **AC-3 证据条**："grep 命中 6 处"复现（`grep -ci apache LICENSE` = 6）；"四件自根提交零改动"复现（`git diff 8e67f0f..HEAD` 于 LICENSE/THIRD_PARTY.md/docs/adr/、test_zero_deps.py、test_version.py、src/mloop/__init__.py = **零输出**）。
- **AC-1/返工核对条**：根提交 8e67f0f 18 文件清单核实；phase_00 §8 返工轮记录与 verdict「返工核对」五点互证；verdict 首列确用裸 AC-1..AC-4 编号（解析伪影防复发措施已落实，与我亲测的伪影机理一致）。
- 附带核验 verdict 证据时效：其"32 个测试文件"为 verdict 时点读数（现 33，系 verdict 之后行 3 工作新增），非失实。

## 四、测试有效性结论

- **test_zero_deps.py**：fresh subprocess（env 仅 PYTHONPATH+PYTHONUTF8）+ `sys.stdlib_module_names` 过滤，断言真实非空转——双向活体证据：①去 `__main__` 排除项即红（复现 `['__main__', ...]`，且 `'__main__' not in sys.stdlib_module_names`=False 已实证，phase_00 §2 记载的"初版被 __main__ 打红"机理成立）；②注入 `import pytest` 即红（~100 模块）。version 断言经 tomllib 独立解析 pyproject 对比 `mloop.__version__`，单源漂移必红。
- **test_version.py**：版本单源纪律有效，pyproject 为权威侧，方向正确。

## 五、收尾

已验证： AC-M0-1..4 四条独立复核全相符（含 gh 远端实证、亲跑 2 passed、变异双向模拟、根提交零漂移、gate 三树一致、D-1/D-13 实地核真）；verdict 3 条证据抽查全部吻合；docs/README 与文档实体相符。
未验证： M0 根提交树本身的 CI 实跑（树级不可能回溯，已按 D-13 口径由 M2 期树绿跑+gate.py 字节一致+本地复跑缓解兜底）；本地门禁 pytest/ruff/mypy 三步我仅复跑了 pytest 腿（ruff/mypy 未独立复跑，其绿由 CI run 53084998602 三 job 全 success 与 verdict 本地复跑记录间接覆盖）。

**总体判断：可追认**——8 条发现全部为低severity/信息级文档一致性与测试面观察项，无一阻断 M0 验收；建议随 M2 收口一并回填 README 状态行（发现 1/2）与 THIRD_PARTY 悬空引用（发现 3）。

## 附录 B：R-C 评审报告（逐字）

## R-C 独立评审（项目红线与治理文档）— mloop @ HEAD 1f07478

### 一、核对表

| # | 项目 | 结论 | 证据 |
|---|---|---|---|
| 1 | LICENSE = Apache-2.0 正本 | 通过 | LICENSE 共 202 行，标准全文（"Apache License Version 2.0, January 2004"，APPENDIX 位于 LICENSE:179），正文未被改写 |
| 2 | THIRD_PARTY.md 登记口径如实 | 通过 | THIRD_PARTY.md:3-4「运行时 none + dev-only pytest/ruff/mypy」与 pyproject.toml:11,20 完全一致；登记范围限定"代码级复用资产"，表空属实（fixtures 全自研合成，phase_01_verdict.md:44 红线扫描佐证） |
| 3 | 三篇 ADR 与规格 D 决定一致 | 通过 | 0001-route.md:12（案 B，Q-01）/ 0002-tech-stack.md:15（Python 3.12+SQLite+argparse+urllib，零运行时依赖，Q-02）/ 0003-license.md:11（Apache-2.0，Q-08）；与 docs/specs/mloop.md §8.2、README.md:12 一致，无过期陈述（0003 一处实物漂移见发现 4） |
| 4 | pyproject dependencies=[] | 通过 | pyproject.toml:11 `dependencies = []`；dev extras 仅 pytest/ruff/mypy（:20）；机器门 tests/test_zero_deps.py 在，phase_01_verdict.md:16 实跑 2 passed |
| 5 | .gitignore 覆盖 | 通过 | .gitignore:7 (.env)、:12 (.harness/autopilot/)、:13 (.harness/auto-run.json)；tracked 树中 .harness/ 仅 4 个声明性文件（flaky-ledger/profile.json/profile.md/session-state.json），无 autopilot 内容、无 .env |
| 6 | 全仓无密钥形态 | 通过 | 树级 git grep sk-/Bearer 串/ghp_/AKIA/xoxb 及长随机串全部零命中；唯一 sk- 命中=tests/test_llm_config.py:42 `"sk-super-secret-key"` 显式占位（离线测试，规则允许）；src 侧密钥纪律在位：llm/config.py:22 `repr=False` + cli.py:419 外部配置路径 + llm/clients.py:65-68 仅调用时注入 header |
| 7 | CI 无过度权限 | 通过 | .github/workflows/ci.yml 仅 actions/checkout@v4 (:16,30) + actions/setup-python@v5 (:17,31)，无第三方 action；无 `permissions:` 放宽声明；g3-timing 引用的 scripts/g3_timing.py 实存（但 pinning 未记录，见发现 5） |
| 8 | README 状态与实际相符 | 部分通过 | 三提交 SHA（8e67f0f/1bff693/0c82755）均实存且主题相符；总体状态"M2 主体已落地、待评审"方向正确；三处滞后见发现 1-3 |
| 9 | docs/README.md 文档地图行项 | 通过（一处缺口） | specs/prd/prd-qa/research×3/adr/plan/ROADMAP/phases/tmp/prd-parts/tmp/tools 全部实存；api_contract.md 如实标"未建"（docs/README.md:14）；docs/tasks/ 目录实存但地图零登记（见发现 6） |
| 10 | 规格 D-7..D-13 登记与 tmp 证据抽样 | 通过 | docs/specs/mloop.md:251-257 全登记；抽样：D-7=audit.jsonl 实存含 approval_requested 行（tmp/bb-verify-r1/tty/doctor-healthy/.mloop/audit.jsonl）；D-8/D-9/D-10/D-11 依据 phase_03_notes.md:81/84/85/91（F-04/F-07/F-08/F-14）全在；D-12=phase_02_gate_review.md:31,36（§2.3）；D-13=tmp/ci-legs-m2a/run-53084212858-summary.md + tmp/g3-timing-r8/r9/r10 系列 |
| 11 | 无 pycache/大文件误入库 | 通过 | 453 个 tracked 文件中 __pycache__/.pyc/.egg-info 零命中；最大 tracked 文件 71KB（docs/research 报告），无大二进制；build/ 与各 cache 目录仅存于工作树且已 ignore |
| 12 | tmp/ 证据命名可溯源 | 通过 | gate-rw6-*/m2-smoke-rw6-*/mutation-rw6-*/ci-legs-m2a//bb-verify-r1//tty-leg-m2a/ 等与 ROADMAP 行 1/3 证据列、phase_00_skeleton.md §8 逐条对得上；tmp/prd-parts+tmp/tools 为 docs/README.md:15-16 显式声明"进 git"的审计轨迹 |

### 二、发现清单

1. 【低】README.md:9 vs :27 — 状态行"M0-M1 accepted"与同表 M0 行"⏳"自相矛盾；ROADMAP 行 1 与 phase_01_verdict.md 均记 M0 待人追认。【已证实】
2. 【低】README.md:27 — M0 括注"AC-M0-2 CI leg blocked on GitHub billing"已过期：phase_00_skeleton.md:17 已回填 passed（run 53084212858 双平台 success），ROADMAP 行 1 备注记“人解除：转 Public 仓解除计费阻塞”。【已证实】
3. 【低】README.md:29 — M2 行 SHA 0c82755 + "gate-2 review"滞后于 ROADMAP 行 3 现状（SHA 3aad60d，机器初审 PASS 10/10，现为 rw7 blocked_on 待人裁环境处置，HEAD=1f07478）。【已证实】
4. 【中】docs/adr/0003-license.md:11 — 声明“含 NOTICE 与版权行填写 MLoop contributors”，但全树 find 无 NOTICE 文件，LICENSE:190 appendix 版权行仍为 `[yyyy] [name of copyright owner]` 占位未填——ADR 陈述与仓库实物漂移（License 文本本身为正本，不构成授权缺陷）。【已证实】
5. 【低】.github/workflows/ci.yml:16-17,30-31 — actions 为 tag pin（@v4/@v5）非 SHA pin，且该 pinning 状态未在 phase_00_skeleton.md/ROADMAP/验收包任何治理文档如实记录（评审口径要求"pinning 状态如实记录"）。【已证实（记录缺失）】
6. 【低】docs/README.md — docs/tasks/（M1/M2 任务包，ROADMAP 行 2/3 均引用）实存但文档地图零登记（全文 grep "tasks" 计 0）；phases 行仅写 `phase_*.md`，未覆盖三份 autopilot-*-handoff.md。【已证实】
7. 【观察】ci.yml 无显式 `permissions:` 块——未放宽（符合口径）但也未最小化声明，GITHUB_TOKEN 取仓库默认；如实陈述，非违规。【已证实】

### 三、收尾

已验证： LICENSE 全文正本、THIRD_PARTY 登记口径、三 ADR 实文、pyproject 零依赖红线、.gitignore 三项覆盖、树级密钥模式零命中（占位 key 仅在离线测试且 src 密钥纪律在位）、CI 仅官方两 action 无权限放宽、README 三 SHA 实存、D-7..D-13 登记与六项证据抽样、453 tracked 文件零 pycache/大文件、tmp 命名可溯源。
未验证： CI 远端实跑本身（仅读 tmp/ci-legs-m2a 归档摘要，未独立调 gh 复核）；D-6 `MLOOP_LIVE_MODEL` 机制实现侧（phase_02_gate_review.md:204 自认"仅文档、M2 前对齐"，本轮未验）；tmp/ 全部 316 个证据文件内容逐个核真（仅抽样）；ADR-0003 NOTICE 缺席系有意豁免还是遗漏（无裁定记录）。

### 四、总体判断

**可追认**——七项发现全部为文档面滞后/漂移（最高为中危的 ADR-0003 NOTICE 陈述与实物不符），零密钥、零依赖红线破例、零入库卫生违规，无阻断项；建议追认时附带修订 README 三处状态行、ADR-0003 与 LICENSE/NOTICE 对齐、补记 CI pinning 状态。
