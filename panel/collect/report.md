# 副屏采集器交付报告

`--once` 通过 `INTERFACE.md` 结构核对，取得真实系统、天气和 8 个行情数据。常驻 180 秒写入 181 份有效 JSON，采集进程的整机 CPU 占用约 **0.005%**。指定 venv 的依赖安装仍待完成。

## 已实现

- `collector.py` 每秒原子替换 `run/state.json`，提供 `--once`，日志按 1 MiB 轮转。
- 接入 psutil、NVML 和 `nvidia-smi` 后备、LibreHardwareMonitor、Open-Meteo 和 Yahoo Chart。物理网卡名单取自 Windows 驱动登记，本机验证纳入 `WLAN 2` 和以太网，排除回环、Tailscale 和 Hyper-V 虚拟网卡。
- 用项目现有的 `panel/INTERFACE.md` 核对接口。本次代码和文档位于 `collect/`，运行产生的状态与日志位于 `run/`。

## 实测

| 项目 | 结果 |
| --- | --- |
| `--once` | 退出码 0。所有字段与接口示例一致，8 个行情顺序正确。Melbourne 为 20.9 °C、Cloudy，RTX 5090 温度 61 °C，ANT 为 116.20 USD、较前收 −1.92%。 |
| 常驻写入 | 从首写到末写 180.000 秒，共 181 次更新。间隔 0.9994–1.0004 秒。读者持续读取，JSON 解码及文件读取错误均为 0，进程在测试结束时仍正常运行。 |
| CPU | 对实际 Python 采集进程读取用户态和内核态累计 CPU 时间。180.46 秒内消耗 0.1875 CPU 秒，按 20 个逻辑处理器归一化约 0.005%，低于 1% 目标。 |
| 行情刷新 | 实测 NIKKEI、KOSPI200、TAIEX 在开盘期间继续刷新。三分钟窗口内，休市行情保留原有时间戳。 |
| 故障处理 | 模拟天气和行情离线时连续写出 3 份状态，`sys` 维持更新，失败警告已记录。另测过失败行情保留 `updated`，以及模拟 NVML 失败后用真实 `nvidia-smi` 取得完整 GPU 指标。 |

## 未完成

- 工作区权限限制对上级 `.venv-panel` 的写入，安装命令的权限审批请求未能发出。`pip show` 确认 `psutil` 和 `nvidia-ml-py` 尚未装入该 venv。验证使用指定 venv 的 Python，通过 `PYTHONPATH` 加载 `collect/.verify-deps` 中临时解包的 `psutil 7.2.2` 和 `nvidia-ml-py 13.620.70`。临时验证目录和 `.pip-tmp` 的清理也被权限机制拦截。
- 本机 LibreHardwareMonitor 离线，CPU 温度与功耗为 `null`。已验证离线行为和模拟传感器数据解析。`agents` 按约定恒为 `null`。
- 常驻实测窗口覆盖秒级写入和开盘行情刷新。天气 10 分钟、休市行情 15 分钟的完整周期未做实时间隔验证。
