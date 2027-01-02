# AV 环境隔离评估（AC-M5-5，TASK-5）

> 升级判据第 3 版点名的处置前置（判据原文见 §3 与 .harness/flaky-ledger.md 第 5 行）：
> 「再挂同签名（不论 56s 窗内外）→ 直接升环境隔离评估（AV/索引器隔离或换环境，运维面需人授权）」。
> 本文件把「临场评估」变成「照单执行」：复发时按 §3 执行序走，不再每轮重新论证。
> 互链：.harness/flaky-ledger.md 第 5 行（r1 机器重验轮 2027-01-01）⇄ 本文件；全史台账第 1-5 行。

## 1. 现排障层盘点（2027-01-02 时点，三件）

### 1.1 重试（代码面，第二道防线）

| 件 | 位置 | 形态 |
|---|---|---|
| Store 连接指数退避 | src/mloop/storage.py:139-156（`_open_connection`；注释 :41「~56s worst case, paid only on the failure path」） | 12 次指数退避（0.25s 起步、封顶 `_CONNECT_BACKOFF_CAP_S`），正常路径零开销；实测 9s 窗（rw4）→56s 窗（rw5）两轮扩窗均被无界持锁耗尽——**rw6 定性「纯重试扩窗对抗无界持锁是输面」，不再扩** |
| scratch 清理有界重试 | src/mloop/evals/checks.py:40（`robust_rmtree`，OSError 精确子集 [winerror 5/32/145+EBUSY/ENOTEMPTY] 6 次/0.5s，其余原样抛） | rw6 引入；消除 gap1 WinError 145（judge fresh pyc 被 AV 持锁成 delete-pending） |
| judge 快照清理有界重试 | src/mloop/evals/runner.py `_rmtree_snapshot`（AC-M5-2 引入；6 次/0.5s，耗尽则遗留临时目录不炸评分） | T2 快照每任务 copytree+rmtree 增加 %TEMP% 流转量（见 §2.4 代价栏） |

### 1.2 卫生（代码面，第一道防线——消除扰动源，rw6 四件）

| 件 | 位置 | 消除的扰动 |
|---|---|---|
| judge 子进程禁字节码 | src/mloop/evals/runner.py `judge_sandbox_env()`（强制 `PYTHONDONTWRITEBYTECODE=1`；AC-M5-2 起并入白名单净化） | scratch 不再产 fresh pyc = WinError 145 直接根源 |
| overlay/eval new 忽略 `__pycache__` | src/mloop/evals/checks.py:97/:106（`_overlaid`）+ src/mloop/cli.py:292-297（`_copy_eval_content`） | pyc 不入 scored 树（兼封 freeze rglob 全树摘 digest 的机器相关隐患） |
| checks 清理改 mkdtemp+robust_rmtree | src/mloop/evals/checks.py:122/:193 | 临时树可预期、清理有界 |
| eval check 的 Store 收缩到写库瞬间 | src/mloop/cli.py:348 附近（cmd_eval_check：Store 只在写结果瞬间打开，不再跨 15-judge 风暴持 db） | db/sidecar 不再暴露于风暴期扫描队列 |

### 1.3 排除（环境面，人的授权动作，已落地且已被证伪「根除」假设）

| 件 | 状态 | 证据 |
|---|---|---|
| Defender ExclusionPath = `C:\Users\27833\AppData\Local\Temp\pytest-of-27833` | 2027-01-01 15:08 UAC 落地（rw7 菜单 A，人裁定）；**3 分钟后 s001 同签名复发（台账族第 9 次）→「排除=根除」被证伪**，但行为学验证当时两连绿+冒烟 24/24 | tmp/excl-result.txt（落地回读）、tmp/gate-post-av-run1/2.log + tmp/m2-smoke-post-av-console-r1.log（落地后绿窗）、tmp/gate-151506-s001-smoke.log（3 分钟后复发）、tmp/env-defender-rw7-r1.log + tmp/env-defender-151506-r1.log（环境只读补证：实时防护 ON、SysMain/WSearch Running、排除值非管理员不可读） |

字段机制诚实披露（rw6 探针口径，维持）：字段持锁者未能在 Win32 层钉死（探针 tmp/repro-rw6-store-ghost.py+4 log：干净 close 即删侧车/外部共享读持侧车不拦重开/share-delete+ghost 不拦/连接存活期独占打开被拒）；AV 实时扫描无界持锁为唯一自洽理论（Defender ON+挂点时序强相关+线程级扰动不可缩比），未实验证实。线程级复现不可缩比证据：phase_03_notes §7.18（36 迭代 0 复现）。

## 2. 隔离选项评估（复发时按收益/代价排序）

| # | 选项 | 预期收益 | 代价与风险 | 判定 |
|---|---|---|---|---|
| A | **专用 TEMP 重定向 + 排除目录前移**：门禁/冒烟进程树以 `TMPDIR/TEMP/TMP` 指向专用目录（如 `C:\mloop-ci-tmp`），该目录整体入 Defender 排除——排除面从 pytest 命名树扩到受控目录，且目录内容可定期清空 | 直击主战场：当前全部已知挂点（Store CANTOPEN/rmtree WinError 145）都在 %TEMP% 风暴树；专用目录内容可控（无用户文件混入），排除的安全权衡面收窄 | ①运维面：建目录+Setx/会话级 env+Add-MpPreference 均需人授权（UAC）；②排除仍不保证根除（r1 教训：排除≠根除——但专用目录+可控内容比 pytest-of-27833 命名树拦截面更可预期）；③需要 runner/交互会话两侧约定同一 env 注入点 | **首选**（复发时第 1 步）：收益直接、可回滚（删目录+移除排除条目即可） |
| B | **计划任务/独立账户跑门禁**（LocalService 或专用低权账户，其 TEMP 天然隔离于用户会话） | 进程树与用户会话索引器/AV 活动解耦；账户级 TEMP 独立 | ①运维面更深（账户/任务计划授权，S418 权限面）；②输出回收与调试链路变长（日志在账户 profile 下）；③单人开发机上收益不确定性高（AV 是系统服务，不分会话） | **次选**（A 无效且复发持续时）：投入大，需人明示授权 |
| C | **容器 runner**（Windows containers / WSL 内跑门禁套件） | 文件系统层隔离最彻底（容器层 TEMP 独立） | ①**PRD Q-06 明文「容器 runner 不进 MVP」**——本评估不推翻产品决策，只登记为 V2 候选；②Windows 容器内 SQLite/WAL+文件锁行为差异需重验；③WSL 路径性能惩罚（/mnt/c 9P 协议）使套件时长不可接受 | **不采用**（Q-06 边界；列 V2 方向备忘） |
| D | 换机/换环境（干净 Windows 或 CI windows-latest 跑全量） | 物理隔离，立竿见影 | 本机开发节奏断裂；CI 已有 windows-latest gate 作业（AC-M0-2）作回归参考，但 D-13 验收口径=Windows 本地证据 | **兜底**（仅验收窗口期临时用，不作常驻） |

## 3. 复发执行序（判据触发后照单走，不临场评估）

触发判据（台账第 5 行第 3 版，原文）：**门禁/冒烟再挂同签名**（`Store._open_connection` CANTOPEN 56s 窗耗尽，storage.py:145 附近；或 rmtree WinError 145 族）**→ 进入本执行序**。

| 步 | 动作 | 授权面 |
|---|---|---|
| 1 | 复跑聚焦该用例（前例：单发抖动聚焦复跑绿=抖动定性，tmp/gate-151506-r1-focus-run1.log 先例）——连续两跑同处挂才按真 bug 走本序后续 | 无人值守可做 |
| 2 | 环境只读补证：`Get-MpComputerStatus`+`Get-MpPreference`（排除值需管理员）+SysMain/WSearch 状态落 tmp/（带轮次文件名） | 无人值守可做（只读） |
| 3 | **选项 A 提案落盘**（本文件 §2.A 的具体命令序列交人）→ **blocked_on 人授权**：建专用 TEMP 目录+env 注入+Add-MpPreference（UAC） | 运维面，需人 |
| 4 | 授权落地后：门禁×2+冒烟全绿=收口；绿窗后 3 分钟内复跑一次冒烟作「复发窗口」探针（r1 教训：绿窗可以只有分钟级） | 无人值守可做 |
| 5 | A 无效（复发持续）→ 选项 B 提案（计划任务/专用账户，需人明示）或人裁定临时走 D（CI 窗口验收） | 运维面，需人 |
| 6 | 任何时候同步：.harness/flaky-ledger.md 追加行（日期/用例/判读/指向本文件执行序步号） | 无人值守可做 |

流程面（是否容忍单发挂=rw7 菜单 B 型复跑追认）始终由人明示，执行者不自开豁免。

## 4. 台账互链登记

- .harness/flaky-ledger.md 第 5 行（r1 机器重验轮，2027-01-01）处置栏指向本文件（TASK-5 落地时追加指针）；
- 本文件 §1-§3 的每次实际启用，在台账新行登记「按 av-isolation-assessment.md §3 步 N 执行」。
