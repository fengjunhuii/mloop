# 项目画像：mloop

> 本文件是栈命令的唯一执行依据（dev-loop 步骤 3/4/6/7 的命令入口）。产出时间 2027-01-01（M0）。

| 键 | 值 | 出处 |
|---|---|---|
| shape | library（CLI/库形态；无 Web 前端，dev-loop 步骤 5 标 N/A） | 规格 3.1 F6：CLI 全套，看板为 M3 只读投影 |
| language | Python ≥3.12（3.12 开发） | ADR-0002 / PRD Q-02 |
| package_manager | pip（dev 安装 `pip install -e ".[dev]"`） | pyproject.toml |
| gate | `python scripts/gate.py`（pytest + ruff check src tests scripts + mypy，一条跑全绿；本地与 CI 同一入口） | ADR-0002 / ci.yml（r9 起纳入 scripts） |
| test | `python -m pytest -q` | pyproject [tool.pytest.ini_options] |
| run_smoke | `python scripts/gate.py` + `python -I scripts/m3_smoke.py`（M3 看板 7737 真打 17 断言 + MCP stdio 真握手；M2 命令面 24 断言脚本 `python -I scripts/m2_smoke.py` 保留回归；M1 六命令脚本存 tmp/m1-cli-smoke-r5/） | M3 收口更新（2027-01-01 r4；上版 M2 r9） |
| lint | `ruff check src tests scripts` | scripts/gate.py 内嵌（r9 起） |
| typecheck | `mypy`（files=src） | pyproject [tool.mypy] |
| 运行时依赖 | 零第三方（机器强制 tests/test_zero_deps.py） | ADR-0002 / 规格 AC-M0-4 |

## 形态裁剪（dev-loop 八步适配）

- 步骤 1 契约：M0 N/A（无端点）；M1 起契约事实源 = 规格 5.2/5.3（实体与 CLI 契约表），落 docs/api_contract.md。
- 步骤 5 前端：N/A（library 形态），「用户可感知行为断言」由 CLI/库级断言承接。
- 步骤 6 e2e：M0 N/A；M1 起以端到端演示脚本承载（AC-M1-6）。
- 步骤 7 冒烟：M0 = run_smoke + gate；后续按形态更新。
