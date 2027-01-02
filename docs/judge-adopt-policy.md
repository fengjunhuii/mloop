# Judge Adopt Policy（AC-M4-13，TASK-13）

第三方判据（LLM judge / 外部评分器）接入 MLoop 前必须逐项声明执行语义，并按本文件的
沙箱化设计要点评审。本文件是接入评审的清单正本：没有声明的判据不予接入。

## 背景

MLoop 的 eval 判据有两类（spec F3.1/F3.4）：确定性检查（本地子进程，无 shell、argv 直构、
显式超时 600s 缺省、超时杀进程）与 judge 命令（`python judge.py --workspace {workspace}
--task {task}` 形态，每任务一个子进程）。判据由 eval 作者提供——接入**第三方**判据
（外部模型评分器、托管评审服务、社区判据包）时，执行方从「仓内可审计的 judge.py」
变成「外部代码/外部服务」，风险面随之改变：评分器可能执行工作区代码、外发工作区内容、
或消耗不可控资源。

## 接入前必须声明的执行语义（逐项，缺一不接）

| # | 声明项 | 要回答的问题 |
|---|--------|-------------|
| 1 | 执行内容 | judge 进程执行什么？本地命令/远程 API/托管服务？其代码来源与版本是否可固定（digest/版本号）？ |
| 2 | 工作区暴露面 | 工作区代码是否被执行（不只是被读取）？工作区文件哪些路径进入 judge 输入？是否有内容外发到第三方端点（外发即须声明端点与数据类别）？ |
| 3 | 网络面 | judge 进程能否出网？能，则列出允许的端点；不能，则声明离线（本地推理/纯文本规则）。 |
| 4 | 超时与资源 | 每任务超时（缺省=eval criterion 的 timeout_seconds，600s）；进程数/内存上限；失败形态（超时=runtime_failure，crash/坏输出=evaluator_error，与 F3.4 映射一致）。 |
| 5 | 评分边界 | score 的取值边界与校验（runner 已拒越界分数）；rubric/claims 类输出如何落到 judge_pending（M2 五态互斥口径，永不与 scored 合并）。 |
| 6 | 可复核性 | 每次调用的请求/响应证据是否落 `runs/<goal>/<rep>/<task>.json`（不含凭证）；判据摘要是否进冻结 digest（F3.3：冻结后判据改动=invalid+重冻结）。 |
| 7 | 密钥纪律 | 判据需要的 key 只经外部凭证文件/环境变量注入，永不入仓/入日志/入归档（D-6 全文适用）。 |

## 沙箱化设计要点（设计输入；可行子集现状见下节）

以下为未来沙箱层的分项设计输入，接入评审时逐条核对现状并记录缺口：

1. **进程隔离**：judge 子进程运行于独立临时目录视图——工作区以只读快照挂载，写路径
   指向独立输出目录（现有 WriteBudget/denylist 只约束 agent 工具，不约束 judge 进程）；
2. **文件系统边界**：白名单式挂载（任务声明所需的最小路径集），denylist 拒绝语义沿用
   X6a（命中即拒，不可审批越过）；
3. **网络门**：默认断网；需要联网的判据显式声明端点白名单，经代理/防火墙层强制
   （OS 级 job object / namespace 隔离，非约定式）；
4. **资源门**：CPU 时间与内存硬限（超限=进程杀死，outcome=runtime_failure），
   与现有 timeout 机制同层实现；
5. **审计闭环**：judge 进程的 argv（脱敏）、退出码、超时/资源事件写入 audit.jsonl
   （D-7 审计动作集扩展）；
6. **降级路径**：沙箱不可用的平台上（如 Windows 家用机无 job object 管理面），判据
   接入评审必须显式声明降级形态并经人确认，不许静默直跑。

## 现状：沙箱可行子集已实现（AC-M5-2，2027-01-02）

上节设计要点的 stdlib 可行子集已落地于 `src/mloop/evals/runner.py`（每任务 judge 子进程）：

| # | 子集 | 实现形态 | 测试 |
|---|------|---------|------|
| 1 | 环境净化 | `judge_sandbox_env()`：**白名单最小集**（COMSPEC/HOME/LANG/LC_ALL/NUMBER_OF_PROCESSORS/OS/PATH/PATHEXT/PYTHONUTF8/SYSTEMDRIVE/SYSTEMROOT/TEMP/TMP/TMPDIR/WINDIR + `PROCESSOR_*` 前缀）+ 强制 `PYTHONDONTWRITEBYTECODE=1`；其余全剥（白名单按键名剔除，新出现的 *KEY*/*TOKEN*/*SECRET*/*CREDENTIALS* 形态与 MLOOP_* 全部默认不透传） | tests/test_judge_sandbox.py |
| 2 | 工作区只读快照 | 每任务 judge 执行前 `shutil.copytree(workspace → %TEMP%/mloop-judge-snap-*/workspace，忽略 __pycache__)`，judge argv 的 `--workspace` 指向快照；每任务新快照=每个 judge 都见 pristine 工作区；运行后有界重试清理（耗尽则遗留临时目录，不让清理失败炸掉已算完的评分） | 同上 |
| 3 | 输出分离 | judge stdout 仍为单行 JSON 评分（B3 契约不破）；judge 的文件写入只落快照目录，随清理丢弃，不落原工作区 | 同上 |
| 4 | 超时杀进程 | 显式 timeout 缺省 600s 不变，超时=runtime_failure | 同上+test_evals_runner |

### 已知边界（如实标注，不可行项不装绿）

- **网络隔离 stdlib 不可行**：Python 标准库无进程级网络隔离原语——需宿主防火墙规则、
  Windows Job Object 网络限制或容器（设计要点第 3 项的强制层），列后续里程碑；接入
  声明第 3 项「网络面」仍是硬门：联网判据必须显式声明端点，当前沙箱**不阻断**其外发；
- **文件系统边界为快照副本形态**，非设计要点第 2 项的白名单挂载严格形态：judge 的
  write 面已与原工作区隔离，read 面未收窄（eval_root 与进程可达文件仍可读）；
- **资源门未实现**（设计要点第 4 项）：仍只有显式超时，无 CPU/内存硬限；
- **PYTHONPATH 不在沙箱白名单**：judge 子进程拿不到宿主 PYTHONPATH——judge 脚本若
  `import mloop`，要求本仓已安装（`pip install -e ".[dev]"` 口径），裸源码目录直跑
  （未安装）会在 judge import 处失败；已安装形态零影响（独立评审 F-3，2027-01-02）；
- X6a denylist 只约束 agent 工具，不约束 judge 进程（语义不变）。

## 接入评审判据（一句话）

一个只读本文件与 eval 声明的人，能回答「judge 会执行什么、看什么、联网吗、
跑多久、分数怎么算、证据在哪、key 在哪」七个问题且全部可核，才算可接入。
