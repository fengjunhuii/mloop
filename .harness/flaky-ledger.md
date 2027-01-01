# 抖动台账

| 日期 | 用例 | 判读 | 处置 |
|---|---|---|---|
| 2027-01-01 | tests/test_cli_m2.py::test_run_crash_breaker_blocks_after_three | gate-r8-run1 单次 `sqlite3.OperationalError: unable to open database file`(Store 连接阶段,Windows %TEMP% 新建 DB 瞬时锁形态);同轮聚焦复跑 10/10 过,全量复跑过——冷启动抖动非真 bug。第二次复现:gate-rw2-run2 单发同签名(1 failed/311 passed,ruff+mypy 绿),聚焦复跑 1 passed 即绿,gate-rw2-run3 全量绿(tmp/gate-rw2-run2/3.log 留档);机器初审独立复跑亦有同族读数——两轮三处同族,定性维持环境抖动 | 复跑绿;若全量再挂同用例先查本台账,不重复排查 |
