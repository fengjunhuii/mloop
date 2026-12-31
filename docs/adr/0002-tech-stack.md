# ADR-0002: 技术栈 = Python 3.12 单语言 + SQLite + argparse + urllib（零运行时第三方依赖）

日期: 2027-01-01 ｜ 状态: 已接受 ｜ 决策人: 用户（PRD Q-02）

## 背景

需选定主语言与关键组件。机制蓝本（agent-runtime/agent-eval-loop/single-agent-loop-kit）均为
Python；loopx 的 Python+TS 双语过渡期已被调研证实为债务（lx E-028）。

## 决定

- 主语言 Python 3.12（≥3.12），全仓单语言；看板前端栈延至 M3 开工前定（Q-02）。
- 状态存储：SQLite（标准库 sqlite3）+ JSONL 台账。
- CLI：argparse（标准库）；HTTP：urllib（标准库）。
- 运行时第三方依赖 = 0（tests/test_zero_deps.py 机器强制）；dev 依赖 pytest/ruff/mypy 不限。

## 备选与落选原因

- typer CLI：体验更好但引入运行时依赖，与零依赖路线冲突（用户选零依赖组合）。
- 双语言 TS：消不了双语过渡债务。

## 代价与回滚

代价：CLI 代码量略增；async/并行执行不进 M1（规格 N8）。
回滚：依赖白名单机制在 8.2/PRD；新增运行时依赖须评审说明理由。
