# 本仓库给代理的规则

| 编号 | 规则 | 层级 | 执行物 | 来源 | 为什么不能更高 |
| --- | --- | --- | --- | --- | --- |
| R-01 | 测试和评测里不写死当前版本号，从清单读取 | test | `tests/test_version_consistency.py::test_no_test_or_eval_hardcodes_the_current_version` | e099c67 | 版本号要同时写在清单和技能头里，安装器按文件读取，无法只留一处 |
