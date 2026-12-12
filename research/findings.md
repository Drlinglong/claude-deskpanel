# TURZX 8.8" 开源驱动方案调研

检索日期：2026-12-11

## 结论

玲珑这块实测为 **Turing/TURZX 8.8" rev. C 串口型号**（`1A86:CA88`、序列号 `CT88INCH`），不是以 `1CBE` VID/PID 标识的 TURZX V1.x USB video-mode 型号。Libre Panel 的硬件表将 8.8" rev. C 列为已支持，并引用用户 `doctor` 报告验证；但它是低速 USB 串口面板。默认动态策略约 1 张/秒、只发变化区域；可选 full motion，但文档没有给 rev. C 8.8" 可持续帧率。因此不应把项目宣传的 50 fps 视频模式理解成适用于本机这块屏。

优先路线：若目标是 Remotion 动画每秒 ≥10 帧，先考虑针对 `CT88INCH` 编写/采用直接帧推送程序，并把每帧先旋转为原生 `480×1920`；不过现有 Go 项目只文档示范 5 fps 压测参数，未给出实测吞吐，≥10 fps 仍未证实。想先获得传感器主题、Open-Meteo 天气和 JSON/MQTT 数据，Libre Panel 的主题与数据模块更完整，但不满足已证实的 10 fps 任意画面推流。官方视频主题或 bezel 的视频播放可作为本地循环背景方案，实时合成能力仍有帧率限制。

## 对比

| 项目 | 是否支持本型号（已验证/未验证） | 推流方式与帧率 | 自定义背景 | 天气/股价/任意数据 | Windows 可用性 | 风险 |
|---|---|---|---|---|---|---|
| **syntensa/libre-panel** | `turing-8.8`（USB serial, rev. C）已支持；HARDWARE.md 称用户设备实测并有 doctor 报告。不是 V1.x USB video 型号。 | 串口图像/区域更新；默认 motion=auto 约 1 fps，只发变化块；full 模式“若硬件跟得上”，没有该型号实测帧数。项目最高 50 fps 宣传针对 USB video mode。 | 有 JSON 主题；Player 可播放文件/视频，但没有证据表明它将任意窗口/虚拟显示器捕获后实时送入 rev. C。Screen 的虚拟显示/镜像功能与该串口推屏路径不能等同。 | Open-Meteo 天气内置，天气/地点可设置；支持 JSON URL、MQTT、Home Assistant 等模块。地点可经 `libre-panel location` 获取经纬度，文档未明确 UI 可直接填经纬度。可用自定义 JSON/MQTT 提供股价/任意字段；股票服务无内置证据。 | Windows 10/11 安装包和便携 zip；首次启动需退出 TURZX 官方程序。 | 文档称面板驱动只发显示命令，不 reset/写入面板存储；视频模式仅支持特定 USB V1.x 面板，非这块 rev. C。天气位置可配程度未证实到精确手填经纬度。 |
| **mathoudebine/turing-smart-screen-python（PR #892）** | PR 已合并，支持范围包括 8.8" V1.x；该型采用 `1CBE` USB bulk 协议。不是本机 `1A86:CA88 / CT88INCH` rev. C。rev C 在项目中由 `lcd_comm_rev_c.py` 支持，但未找到对这块 8.8" rev C 的独立明确验证。 | Python 逐帧发送图像；整帧方法使用 `DisplayPILImage`，但项目没给 8.8" rev C 的 FPS 实测。不可把 V1.x PR 的支持当成整帧串口 10 fps 证据。 | 任意 PIL 图片可由调用方绘制后写屏；不是现成的 HTML/窗口捕获视频管线。可自行合成 Remotion 导出的每帧。 | 自带监控主题和传感器；天气可接自定义数据/插件或改代码，股票同样需自行接入并渲染，没有核实到内置股票/API 输入配置。 | Windows/Python 可用，需自行部署依赖、指定 COM 口和配置。 | 需独占串口，运行前退出官方程序；高分辨率整帧串口带宽/稳定帧率未证实。 |
| **slipalison/bezel** | 仓库列 Turing rev C 2.1–8.8"，8.8" 为硬件验证；也列 TURZX USB generation。 | 官方描述视频背景最高约 15 pictures/s；rev C 主题视频由屏幕播放/程序叠加；未找到任意窗口捕获实时推屏声明。 | 支持主题视频背景及存储卡/面板视频播放。 | 可用主题/传感器；任意数据适配和股票模块未证实。 | 有 Windows CLI/release；同样需要先停止其他占用面板的程序。 | 项目规模/采用度较小；写入/启动存储视频会持久改变面板媒体/启动设置，使用前需了解相应命令。 |
| **MiniGrayGay/turzx_88inch** | 明确面向 Turing 8.8" Rev C，仓库称支持 ROM 90 的 BGRA；作者代码说明自测，但没有找到独立验证报告。 | Go 常驻服务，HTTP/Named Pipe/WebSocket 收图；全屏 `480×1920`，可接外部渲染帧。仓库的 FPS 压测命令默认 5 fps、支持配置目标 fps；实际持续吞吐结果未给出，10 fps 未证实。 | 任意程序生成 PNG/BGRA，再通过本地 HTTP/WebSocket 推送；适合自制合成器。不是视频流解码器，需调用端逐帧生成/上传。 | 驱动接口只传图片，不带天气/股价数据层；可在上游程序中调用任意 JSON/HTTP 服务并合成。 | Go 可构建 Windows 程序；仓库提供 Windows Named Pipe/HTTP 示例。 | 常驻占用串口，须退出官方程序；`show` 会持续传帧但不能把 10 fps 当成已验证。其默认启动画面编译进程序；文档没有证据说明会写固件。 |
| **0525:A4A7（SoC Gadget Serial）** | 这是实测中独立的 Allwinner Linux SoC Gadget Serial 接口，不是上表的 `1A86:CA88` MCU 串口，也不是 TURZX V1.x 的 `1CBE` USB bulk。 | 未找到这些开源驱动通过该接口传输 H.264 文件/流的实现或协议证据。 | 未证实。 | 未证实。 | Windows 枚举为串口设备；开源项目未核实有针对它的 host 驱动。 | 不应假定“Gadget Serial”可直接当视频输入；这里无依据建议向其发送视频数据。 |

## 重点核查

### 1. Libre Panel：设备分类、功能和边界

- [HARDWARE.md：连接类型及协议差异](https://github.com/syntensa/libre-panel/blob/main/docs/HARDWARE.md) 将旧款 USB serial 与 V1.x USB 分开：rev C 通过虚拟 COM 口传图，V1.x 设备是 `1CBE` USB device，直接收压缩图像。
- 同一硬件表将 `turing-8.8` 列为 1920×480、USB serial、rev C、supported，并注记“verified on the hardware”及 owners 的 doctor report。另一条 `turing-8.8-usb` 则是 V1.x、单独的 USB model。用户的 `CT88INCH` 序列号与文档对 8.8" rev C 的睡眠态识别说明相符；文档没有逐字列 `1A86:CA88` VID/PID，但整体分类与本机 MCU 端口吻合。`0525:A4A7` 是另外的 Linux gadget 接口，不能据此把 MCU 屏归为 USB video mode。
- USB serial 章节说明：默认 `motion = "auto"` 为每秒一张、最多四个变化块；整屏首次画面需数秒；full motion 虽可开启，但文档只说“if it keeps up”，没有给 8.8" rev C 测得的帧率。
- 50 fps 说明明确关联 TURZX USB panels 的 video mode。硬件表给出的 9.2"/12.3" video-mode 实测不适用于 rev C 8.8"。
- Windows 10/11 可用安装包或 portable zip；文档要求先退出厂商应用，因为它独占面板。驱动只发显示命令，不 reset；项目称不写面板存储/不碰固件。天气服务默认关闭，来源为 Open-Meteo；项目界面/命令行允许设天气地点。主题为 JSON，可配置任意 JSON URL、MQTT、Home Assistant 等数据项。未发现自带股票报价源。
- **Screen/Player 不等于高帧率任意窗口推送。** 文档提到的 Screen 包括 capture/mirror/extend 等应用功能；Windows 虚拟显示驱动属于另一条屏幕输出路径。没有找到“把任意窗口或虚拟显示器以 ≥10 fps 捕获并送进 rev C 串口面板”的明确支持说明。Player 是视频/图片播放功能；其文件播放不能作为实时桌面捕获性能承诺。

### 2. Python 项目和 PR #892

- [PR #892](https://github.com/mathoudebine/turing-smart-screen-python/pull/892) 已于 2026-04-12 合并，列出 TURZX 8.8" V1.x（1920×480）等新 USB 型号；这些型号的 USB VID/PID 分类不同于本机 rev C MCU 的 `1A86:CA88`。
- [lcd_comm_rev_c.py](https://github.com/mathoudebine/turing-smart-screen-python/blob/main/library/lcd/lcd_comm_rev_c.py) 实现 rev C 的图像发送，但没有找到 8.8" `CT88INCH` 整帧 BGRA 或持续 FPS 的基准数据。对目标帧率不能凭协议代码推断。
- 可通过 [Control screen from your own code](https://github.com/mathoudebine/turing-smart-screen-python/wiki/Control-screen-from-your-own-code) 导入驱动，在自己的程序中绘制 PIL 图像并写屏；气象、JSON/HTTP、股价可由调用端自行取数和叠加。官方仓库自身主要是系统监控模板，没查到现成的任意 HTTP JSON/股价配置界面。

### 3. 另外两个驱动

- [bezel](https://github.com/slipalison/bezel) 将 Turing rev C 8.8" 列为硬件验证，支持主题视频和存储卡媒体管理；仓库声称视频背景约 15 fps。它适合主题/本地视频路线，不能据此认定能将任意窗口实时投屏。
- [turzx_88inch](https://github.com/MiniGrayGay/turzx_88inch) 是更贴近此设备的 Go 常驻服务，接收图片路径、Base64 图片或 HTTP 图片上传，适合自制上游合成器；驱动自身不处理天气/行情。虽有帧率压测入口，README 默认压测目标为 5 fps，没有公开结果证明达到 10 fps。

### 4. H.264 / SoC 端口判断

HARDWARE.md 把 rev C 串口和 `1CBE` V1.x USB video mode 分开；现有 Libre Panel video-mode 描述针对后者，且没有证据指向 `0525:A4A7` gadget serial。`bezel` 对 rev C 的视频播放路线是把媒体存入面板存储、由屏幕播放；它不证明 SoC Gadget Serial 可接收 H.264。故本次检索结论为：**0525:A4A7 是否能收 H.264 未证实；没有查到所列开源项目通过该端口实现 H.264 流/文件发送。**

## 关键链接

- [Libre Panel 仓库与安装说明](https://github.com/syntensa/libre-panel)
- [Libre Panel HARDWARE.md](https://github.com/syntensa/libre-panel/blob/main/docs/HARDWARE.md)
- [Libre Panel ARCHITECTURE.md（模块、服务、统计）](https://github.com/syntensa/libre-panel/blob/main/docs/ARCHITECTURE.md)
- [Libre Panel PR/issue #20（rev C 8.8 doctor 验证记录，硬件表引用）](https://github.com/syntensa/libre-panel/issues/20)
- [Libre Panel 天气地点与数据配置入口](https://github.com/syntensa/libre-panel)
- [Turing Smart Screen Python PR #892](https://github.com/mathoudebine/turing-smart-screen-python/pull/892)
- [Python rev C 驱动文件](https://github.com/mathoudebine/turing-smart-screen-python/blob/main/library/lcd/lcd_comm_rev_c.py)
- [Python 项目：从自己的程序控制屏幕](https://github.com/mathoudebine/turing-smart-screen-python/wiki/Control-screen-from-your-own-code)
- [Bezel 项目](https://github.com/slipalison/bezel)
- [MiniGrayGay/turzx_88inch README](https://github.com/MiniGrayGay/turzx_88inch)

