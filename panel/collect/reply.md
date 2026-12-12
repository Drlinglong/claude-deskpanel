采集器已实现。`--once` 输出符合接口结构，取得了真实的系统、天气和全部 8 个行情数据。常驻运行 180 秒，原子更新 181 次，读取与解析错误均为 0，采集进程占整机 CPU 约 **0.005%**。

指定 venv 的依赖安装仍未完成，权限审批请求未能发出。实测使用指定 venv 的 Python，通过 `PYTHONPATH` 加载工作区的临时依赖。本机 LibreHardwareMonitor 离线，CPU 温度和功耗按约定为 `null`。

[运行说明](J:/claude-backdrops/lab/turzx/panel/collect/README.md) · [实测报告](J:/claude-backdrops/lab/turzx/panel/collect/report.md)