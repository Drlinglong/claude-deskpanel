# 任务：给一块 TURZX 8.8" 副屏找绕开官方软件的开源驱动方案（联网检索，中文汇报）

## 硬件事实（本机实测）
- Windows 11。屏幕横放，1920×480（协议原生 480×1920）。
- 设备管理器里同时有两个 USB 串口：
  - `USB\VID_1A86&PID_CA88`，iSerial `CT88INCH`（COM3），是 MCU。
  - `USB\VID_0525&PID_A4A7`（COM4），是 Allwinner Linux SoC "Gadget Serial"。
- 官方软件 TURZX V3.02 是 .NET 程序，主题是 `.turtheme` 加 h264 背景视频。
- 官方软件的天气城市搜索不可用：本地城市 搜不到，连国内城市也搜不到。它也没有股价。

## 想要的效果
自己的循环动画背景（我们用 Remotion 渲染的 1920×480 视频），叠加实时数据：CPU/GPU/RAM/网速，以及官方软件没有的数据，比如天气（Open-Meteo 之类）、股价、任意 JSON/HTTP 数据。最理想的是能把我们自己渲染的画面（HTML 页面或程序帧）实时推到屏上，每秒 ≥10 帧。

## 请查清并对比（重点是前两个）
1. syntensa/libre-panel（GitHub，Rust，GPL-3.0）。要查清：
   - 这块 8.8"（1A86:CA88 + 0525:A4A7, CT88INCH）在它的 docs/HARDWARE.md 里算 "Turing / TURZX USB video mode"，还是 "Turing Smart Screen COM port（rev C）"？是否已在真机上验证？
   - "Screen / 虚拟显示器镜像" 与 "Player" 能否把一个窗口或虚拟显示器实时推给这块屏？帧率多少？
   - 主题格式能否用自定义视频背景？JSON/HTTP/MQTT 模块能否接天气和股价？它自带的天气用什么数据源，能否设置任意经纬度（Melbourne 约 -38.19, 144.30）？
   - Windows 安装方式；是否需要先退出官方 TURZX；会不会写固件或启动画面（变砖风险）。
2. mathoudebine/turing-smart-screen-python：PR #892（TURZX 8.8 V1.x）与 lcd_comm_rev_c.py 对 CT88INCH 的支持。帧率能到多少（整帧 BGRA 走串口）？它的天气和自定义数据怎么接？
3. 顺带看 slipalison/bezel、MiniGrayGay/turzx_88inch（Go 常驻驱动，HTTP/WebSocket 接收画面），各一两句：成熟度如何、能否推任意画面。
4. 0525:A4A7 这一侧是否能直接接收 h264 流或文件（"video mode"）？哪个项目实现了？

## 输出
写到 `findings.md`。结论先行：
- 第一段推荐哪条路、为什么。
- 然后一张对比表，列：项目、是否支持本型号（已验证/未验证）、推流方式与帧率、自定义背景、天气/股价/任意数据、Windows 可用性、风险。
- 最后列出关键链接（具体到文件或 issue）。
少写限定语。不确定的地方标"未证实"并给出出处，不要猜。不要安装或运行任何东西，不要碰串口。
