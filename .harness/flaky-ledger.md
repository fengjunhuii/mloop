# 抖动台账

| 日期 | 用例 | 判读 | 处置 |
|---|---|---|---|
| 2027-01-01 | tests/test_cli_m2.py::test_run_crash_breaker_blocks_after_three | gate-r8-run1 单次 `sqlite3.OperationalError: unable to open database file`(Store 连接阶段,Windows %TEMP% 新建 DB 瞬时锁形态);同轮聚焦复跑 10/10 过,全量复跑过——冷启动抖动非真 bug | 复跑绿;若全量再挂同用例先查本台账,不重复排查 |
