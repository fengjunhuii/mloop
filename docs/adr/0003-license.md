# ADR-0003: License = Apache-2.0

日期: 2027-01-01 ｜ 状态: 已接受 ｜ 决策人: 用户（PRD Q-08）

## 背景

开源 License 需在立项时锁定。

## 决定

Apache-2.0，含 NOTICE 与专利授权条款；版权行填写 MLoop contributors。

## 备选与落选原因

- MIT：更简但无专利授权条款；六候选中 rt/lx/rel/kit 均为 Apache-2.0 先例。

## 代价与回滚

代价：合规文本较长。
回滚：pre-1.0 阶段（单作者、无下游）可改 License；一旦有外部贡献者需全体同意。
