# 阶段笔记：M0 骨架（phase_00）

日期：2027-01-01 ｜ 规格：../specs/mloop.md（已确认）｜ 里程碑：M0（AC-M0-1..4）

## 1. 任务契约四行

- 改哪些文件：仓库新建全部文件（pyproject/src/tests/scripts/.github/docs/.harness/README/LICENSE/THIRD_PARTY）
- 依赖谁：Python 3.12.10（本机）、pip dev 工具（pytest 8.x/ruff 0.17.6/mypy 2.5.0）
- 怎么算完成：AC-M0-1..4 全过 + gate 全绿 + 提交
- 验收命令：`python scripts/gate.py`（本地==CI 同一入口）

## 2. AC 对账

| AC | 结果 | 证据 |
|---|---|---|
| AC-M0-1 仓库+三目录骨架 | passed | git init（main）；src/tests/.github 存在，`ls` 可断言 |
| AC-M0-2 CI 双平台 | passed（2027-01-01 回填） | 用户转 Public 仓解计费阻塞后 CI 实跑：run 53084212858 gate windows+ubuntu **双平台 success**（312 用例/ruff/mypy，入口=scripts/gate.py 与本地同一）；证据 tmp/ci-legs-m2a/run-53084212858-summary.md |
| AC-M0-3 THIRD_PARTY.md + 三篇 ADR | passed | THIRD_PARTY.md（Apache-2.0 登记）；docs/adr/0001/0002/0003 存在 |
| AC-M0-4 运行时零第三方 | passed | tests/test_zero_deps.py（fresh subprocess + sys.stdlib_module_names 过滤） |

门禁证据：`python scripts/gate.py` → pytest 2 passed / ruff clean / mypy clean，gate PASSED（2027-01-01 本机）。
mutation 抽查：test_zero_deps 初版被 `__main__` 引导模块真实打红（过滤器漏项），修正后转绿——断言有效性的活体证据。

## 3. 步骤裁剪声明（八步适配，library 形态）

- 步骤 1 契约：N/A（M0 无端点）；契约事实源=规格 5.2/5.3，M1 起落 docs/api_contract.md。
- 步骤 3 单测：2 个测试文件（版本单源纪律+零依赖），mutation 抽查已做（见上）。
- 步骤 4 独立评审位：低风险骨架包，**减做**（无业务逻辑、无接口、全部声明性文件）；风险分级依据 dev-drive gate-contracts。
- 步骤 5 前端：N/A（library 形态，画像已记）。
- 步骤 6 e2e：N/A（M0 无用户可感知行为；M1 起 AC-M1-6 端到端承载）。
- 步骤 7 冒烟：run_smoke（import+版本输出）与 gate 同源执行，通过。

## 4. 歧义词豁免裁定（preflight ambiguity，7 行）

规格第 26/27/31/33/72/104/237 行命中「优化/改进」——均为产品域术语（指被评测的信号改进），
非「相关/等/类似」类范围模糊词；裁定**豁免**，不改写。（裁定人：主会话，依据=规格上下文）

## 5. 踩坑与坑回写判定

1. pip 装的 ruff/mypy exe 不在 Git Bash PATH → gate 改 `python -m` 模块调用（CI 同样适用）。
   判定：工具链小坑，值得回写 dev-known-pitfalls toolchain（Windows PATH 类）——提名，收口对账。
2. rt 版本漂移教训预防：test_version.py 单源一致性测试从 M0 建起。
3. preflight profile 六键要求对象结构（cmd/source）——首版字符串形式被检查器打回，按器修正。

## 6. 遗留与承接

| 现象 | 期望 | 去处 |
|---|---|---|
| AC-M0-2 CI 实跑未发生 | push 到 GitHub 远端后 CI 双平台转绿 | blocked_on：等用户建远端+授权 push；本地 gate 已绿 |
| run_smoke 仅为 import 冒烟 | M1 随 CLI 落地更新 profile.run_smoke | M1 阶段 |
| 契约文档 docs/api_contract.md 未建 | M1 从规格 5.2/5.3 播种 | M1 阶段 |
| 开发大纲建档 | 建于 docs/phases/ROADMAP.md，后按 dev-drive 契约迁 docs/plan/ROADMAP.md（2027-01-01） | 本提交 |

## 7. 独立评审记录

低风险包减做（声明见 §3）；本表保留为空位，高风险阶段（M1 内核/评测门）必填三样产出。
