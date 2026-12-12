# 任务：查清 Turing/TURZX 8.8" rev C 面板"屏幕自己播视频 + 电脑叠加数据"的协议（读开源代码，中文汇报）

## 背景（已实测）
- 面板：Turing 8.8" rev C，HELLO 返回 `chs_88inch.dev1_rom1.90`，数据口 `0525:A4A7`（COM4），MCU 口 `1A86:CA88`（序列号 CT88INCH）。原生 480×1920，横放用作 1920×480。
- 我们用自己写的 Python 驱动推图，实测吞吐：整帧 BGRA 255 ms（3.9 fps）；864×480 局部更新 127 ms（7.9 fps）；640×240 为 46 ms；400×120 为 15 ms。协议参考 mathoudebine/turing-smart-screen-python 的 `library/lcd/lcd_comm_rev_c.py`。
- 结论：电脑逐帧推流太慢。官方 TURZX 软件能在这块屏上以 24fps 放 h264 背景视频，同时显示实时数据，所以视频必定是面板自己解码的。

## 要查清的
1. 怎么把一段 h264/mp4 存到面板上并让它循环播放：上传、列目录、删除、播放、停止、设为开机/待机播放的命令字节、分块规则、应答格式，以及格式要求（分辨率、是否要旋转成 480×1920、profile、码率、帧率、容器还是裸 .h264）。
2. 面板播放视频时，电脑能否再发 UPDATE_BITMAP（0xCC）这类局部更新、把数据画在视频上面？
   - 叠加层会不会被下一帧视频覆盖？是否有透明 BGRA 的叠加模式（ROM ≥ 88 用 4 字节 BGRA，带 alpha）？
   - 官方软件是怎么做"视频背景 + 文字控件"的？
3. 存储容量、文件数量限制，和变砖相关的风险（例如往启动区写错文件）。

## 主要来源
- slipalison/bezel（Rust + Tauri，自称"every protocol reverse-engineered, SD card and video"），重点看它的 docs/reverse-engineering/ 和 rev C 设备代码。
- syntensa/libre-panel 的 docs/protocol/serial.md 与 rust/devices/src/turing_rev_c.rs。
- mathoudebine/turing-smart-screen-python 的 rev C 实现，包括 STOP_VIDEO 0x79、STOP_MEDIA 0x96 和 STARTMODE_VIDEO 附近的代码。
- 相关 issue 和 PR。

## 输出
写到 `findings.md`。
- 结论先行：这条路能不能走、最小可行步骤是什么。
- 再给每个命令的字节格式表，注明出处（文件加行号或链接）。
- 最后列风险。不确定的地方标"未证实"，不要猜。
- 只读检索，不要运行任何东西，不要碰串口。
