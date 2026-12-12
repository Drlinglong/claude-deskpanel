# 副屏数据采集器

在 Windows PowerShell 中，从 `panel/` 目录运行。

```powershell
..\.venv-panel\Scripts\python.exe -m pip install -r collect\requirements.txt
..\.venv-panel\Scripts\python.exe collect\collector.py
```

常驻进程每秒原子替换一次 `panel/run/state.json`，按 `panel/INTERFACE.md` 输出。按 `Ctrl+C` 停止。日志写到 `panel/run/collector.log`，单文件达到 1 MiB 时轮转，保留一份 `collector.log.1`。

以下命令等待各数据源完成一次查询，打印一份 JSON 后退出。8 个行情请求串行错开，正常约需 15 秒。

```powershell
..\.venv-panel\Scripts\python.exe collect\collector.py --once
```

| 数据 | 数据源与刷新频率 |
| --- | --- |
| CPU 负载、频率、内存、网速 | psutil，每秒采样。网速为两次计数器之差除以实际间隔，单位为 bytes/s。每 30 秒读取 Windows 驱动登记的物理网卡名单。 |
| RTX 5090 | NVML，每秒读取负载、温度、核心频率、功耗和显存占比。NVML 出错后，每 10 秒运行一次 `nvidia-smi --query-gpu`，每 30 秒尝试恢复 NVML。 |
| CPU 温度与功耗 | LibreHardwareMonitor 的 `http://127.0.0.1:8085/data.json`。在线每秒读取，离线每 30 秒重试，同一次离线只记一条警告。 |
| 天气 | Open-Meteo，每 10 分钟取当前天气和当日温度范围，时区 `Australia/Melbourne`。 [Open-Meteo 文档](https://open-meteo.com/en/docs) |
| `launches` | The Space Devs Launch Library 2.3.0，无需密钥。每轮最多两次 GET，完成后至少等一小时。 [Launch Library 2 文档](https://ll.thespacedevs.com/docs) |
| `sky` | 在本机按 `location.toml` 的坐标和时区计算。日月升落按当地日期缓存，月相和照明比例按分钟更新。 |
| 行情 | Yahoo Chart，按接口给出的常规交易时段判定开休市。开盘每 60 秒查一次，休市每 15 分钟查一次，任意两次请求至少间隔 2 秒。 |
| `agents` | 恒为 `null`。 |

天气和行情请求失败时，保留该进程上次取得的值和 `updated`。首次成功前，相应数据字段为 `null`。断网时，`sys` 继续更新，本机 LibreHardwareMonitor 离线时 `sys.cpu.temp_c` 和 `sys.cpu.power_w` 为 `null`。本机尚未安装 LibreHardwareMonitor。

`launches` 包含最多 8 条 `upcoming`、4 条 `recent` 和成功刷新时间 `updated`。每项的 `net` 为 UTC Unix 秒，`webcast_live` 缺失时为 `null`。两次请求都成功才发布新快照。连续失败按 1、2、4、8 小时退避，429 至少等待两小时，并遵从更长的 `Retry-After`。

`sky` 的事件时间使用当地 `HH:MM`，当天没有对应升落时该值为 `null`。`golden_hour` 是傍晚太阳下降至 6° 的时刻，`day_length_min` 为日照分钟数，`moon_illumination` 为 0–100 的百分数。下次满月和新月以当地 `YYYY-MM-DD` 表示。本机无 IANA 时区数据库时，使用维州自 2008 年实行的夏令时规则。

## 地点

天气和日月升落用的地点默认是 Melbourne。想换成自己的城市，把 `location.example.toml` 复制成 `location.toml`（git 会忽略它），改里面的地名、经纬度和时区，再重启采集器。场景上显示的地名就是这里的 `place`。
