# 抖动台账

| 日期 | 用例 | 判读 | 处置 |
|---|---|---|---|
| 2027-01-01 | tests/test_cli_m2.py::test_run_crash_breaker_blocks_after_three | gate-r8-run1 单次 `sqlite3.OperationalError: unable to open database file`(Store 连接阶段,Windows %TEMP% 新建 DB 瞬时锁形态);同轮聚焦复跑 10/10 过,全量复跑过——冷启动抖动非真 bug。第二次复现:gate-rw2-run2 单发同签名(1 failed/311 passed,ruff+mypy 绿),聚焦复跑 1 passed 即绿,gate-rw2-run3 全量绿(tmp/gate-rw2-run2/3.log 留档);机器初审独立复跑亦有同族读数——两轮三处同族,定性维持环境抖动。第四次复现:gate-rw1-run2(行 1 返工轮)单发同签名换用例 tests/test_cli_m2.py::test_f02_resume_takes_over_dead_holder_and_expired_lease(Store 连接阶段,expired-TTL 腿 goal new,1 failed/311 passed,ruff+mypy 绿),gate-rw1-run3 全量绿、红点未复现(tmp/gate-rw1-run1/2/3.log 三份留档);同族累计 ≥3 次→按台账规则处置:维持环境抖动定性+登记 unverified 挂账(phase_01_package.md #6),Store 连接重试加固属 M2 代码面改动,行 1 返工轮不扩范围,留行 3 后续轮处置 | 复跑绿;若全量再挂同用例先查本台账,不重复排查;连续两跑同处挂才升真 bug |
