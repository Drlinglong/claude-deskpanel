# 份 B：副屏数据采集程序（本任务是 2 个并行任务之一，只做本简报里的事）

先读 `..\INTERFACE.md`。你只写 `collect/` 目录（另一个 Codex 在写 `daemon/`，不要碰它，也不要碰 `revc.py` 和 `scenes/`）。不要打开串口，不要碰副屏。

## 目标
写一个常驻程序 `collect/collector.py`：每秒原子写一次 `run/state.json`，格式严格按 INTERFACE.md。用 `..\.venv-panel\Scripts\python` 运行。新增依赖写进 `requirements.txt`，并装进这个 venv。

## 各数据项
- **sys**
  - CPU 负载、内存、网速用 psutil。网速按两次采样的差算 bytes/s，取所有物理网卡之和，排除回环和虚拟网卡。
  - GPU（NVIDIA RTX 5090）的负载、温度、核心频率、功耗、显存占比：优先用 NVML（`nvidia-ml-py`），失败时退回 `nvidia-smi --query-gpu`。不要每秒起一个 nvidia-smi 进程。
  - CPU 温度和功耗只有 LibreHardwareMonitor 的网页服务能给（`http://127.0.0.1:8085/data.json`，本机现在没装）。它在线就用，不在线就写 `null`，并每 30 秒重试一次，不要刷屏报错。CPU 频率用 psutil 或 LHM。
- **weather**：Open-Meteo（不需要 key），地点 Melbourne，纬度、经度见 `location.toml`，时区 `Australia/Melbourne`。取当前温度、体感温度、天气代码、风速、是否白天、当日最高和最低；每 10 分钟刷新一次。`text` 用 WMO 代码映射成简短英文（Clear、Partly cloudy、Cloudy、Fog、Drizzle、Rain、Showers、Storm 等）。
- **quotes**：Yahoo 图表接口 `https://query1.finance.yahoo.com/v8/finance/chart/<symbol>?range=1d&interval=5m`，带普通浏览器 User-Agent，已实测 8 个代码都能取到。顺序和 label 如下：

  | 代码 | label |
  |---|---|
  | ANT | ANT |
  | ^IXIC | NASDAQ |
  | ^GSPC | S&P 500 |
  | ^SOX | SOX |
  | IGV | IGV |
  | ^N225 | NIKKEI |
  | ^KS11 | KOSPI |
  | ^TWII | TAIEX |

  `prev` 用 `chartPreviousClose`，`chg_pct` 自己算。`market_open` 按 meta 里的 `currentTradingPeriod.regular` 判断。开盘中的代码每 60 秒刷新，休市的每 15 分钟刷新，各代码错开请求，不要一次并发 8 个。
- **agents**：恒为 `null`（以后另派）。

## 健壮性
- 任何数据源失败都不能让程序退出：保留上次的值和它的 `updated` 时间，记 warning。
- 断网时照常每秒写 sys。
- 日志写 `run/collector.log`，按大小轮转，上限 1MB。
- 稳态 CPU 占用目标：任务管理器里低于 1%。
- 提供 `--once`：采一次、打印 JSON、退出，用于测试。

## 完成标准
1. `python collect/collector.py --once` 输出的 JSON 完全符合 INTERFACE.md 的结构，sys、weather、quotes 有真实值。
2. 常驻运行 3 分钟：state.json 每秒更新，没有异常；附上 CPU 占用的实测数字。
3. 写 `collect/README.md`：怎么运行；各数据源和刷新频率；已知的 null 项。

## 汇报
写到 `collect/report.md`：结论先行，写明做了什么、实测结果、没做到的地方。少写限定语。遇到需要判断的地方（例如某个数据源不可用要换源）先停下写进报告，不要自作主张换收费服务。
