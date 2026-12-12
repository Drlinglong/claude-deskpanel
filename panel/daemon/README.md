# TURZX 副屏常驻程序

在 `panel/` 中用 PowerShell 运行。共用的 Python 3.13 环境在 `..\.venv-panel`，已提供 pyserial、Pillow 和 NumPy。默认 Corp 场景还需要 PATH 中的 `ffmpeg` 和本地 MP4。请先退出官方 TURZX 软件，确保串口只有一个写入者。已有常驻进程时，直接编辑配置或使用下面的触发文件。

```powershell
..\.venv-panel\Scripts\python.exe -B .\daemon\paneld.py
..\.venv-panel\Scripts\python.exe -B .\daemon\paneld.py --scene placeholder
```

前台按 Ctrl+C 可正常退出。程序会等待当前串口事务结束，发送全透明图层，屏端视频保持循环。Windows 强制结束进程或在串口不可用时退出，可能来不及清除图层。

## 配置和运行中控制

编辑并保存 `daemon/config.toml` 即可切场景或调亮度。程序约每秒加载一次文件，保留最后一份有效配置。编辑器支持原子保存时可以启用。用 `--config 路径` 可以指定另一份配置，所有相对路径均以该 TOML 所在目录为准。

| 配置项 | 含义 |
| --- | --- |
| `scene` | 当前场景，取下方 `[scenes.<name>]` 中的名字。 |
| `brightness` | 0–100 的整数百分比，使用运行时亮度命令。 |
| `state_path` | 采集端 JSON 文件，默认 `../run/state.json`。程序只读。 |
| `scenes.<name>.video` | 已编码为面板原生 480×1920 方向的本地 MP4。 |
| `scenes.<name>.panel_file` | `/mnt/UDISK/video/` 下的文件名，须以 `claude-` 开头，以 `.mp4` 结尾。中间可用 ASCII 字母、数字、点、下划线和连字符。 |
| `scenes.<name>.module` | 提供 `render(state, t)` 的 `scenes.<name>` 模块。省略时用 `scenes.placeholder`。 |
| `scenes.corp.actor_fps` | `24` 按原生帧率在 PC 上解码人物。`12` 每两帧取一帧。`0` 或省略时由屏端播放动作。命令行 `--actor-fps` 可覆盖。 |
| `scenes.corp.tape_fps` | `60` 配合 `actor_fps = 24` 单独调度底条。设为 `0` 或省略时跟随 PC 人物。屏端播放时底条目标为 20 fps。所有模式滚速均为 70 px/s。 |
| `scenes.<name>.idle_min`、`idle_max` | 自动待机动作的随机等待区间，单位为秒，默认 900 和 1800。两值须为正数，下限可等于上限。 |

`--scene` 覆盖初始选择，直至修改 TOML 的 `scene` 值。只改亮度时保留当前场景。启动、切场景或重连时按字节数核对同名视频，尺寸不符才上传。要更新字节数恰好相等的视频，请使用新的 `claude-` 文件名。

状态读取失败时沿用上一次有效 JSON，依据其中的 Unix 秒时间戳 `ts` 判断更新是否超过 10 秒。超时或尚无有效状态时，传给绘制函数的副本含 `stale: true`。

日志在 `run/paneld.log`，达到 1 MiB 时轮转并保留一份旧日志。加 `--timing` 每约 10 秒汇总人物和底条的写入频率、间隔 P95 和最大值、流量、重发次数和跳过的帧数（人物/底条）。同一包里两个区域都有变化时分别计一次。日志用主机写完的时间，无法直接测物理屏刷新率或可见闪烁时长。`--debug` 还可记录屏端模式每轮的状态和字节数。

## 场景动作

为场景设置 `[scenes.<name>.key]`，填入待机视频的首个关键帧 `first`、关键帧间隔 `every` 和总帧数 `length`。每段动作使用一个 `[scenes.<name>.actions.<action>]` 表，填写本地 MP4 路径 `video`、屏端 `claude-*.mp4` 文件名 `panel_file`、24 FPS 下的总帧数 `frames` 和 `trigger`。动作首尾应与待机关键帧对齐。

Corp 在 PC 上播放人物时，屏端持续循环待机背景。仅同步待机文件，动作直接读本地，进出动作期间继续发像素差分。请保留本地视频，换素材时同步核对帧数。想降低 USB 占用时，可先把 `tape_fps` 设为 `0`。回到 `actor_fps = 0` 会恢复屏端动作文件同步，可能上传视频和清理其他场景的 `claude-` 文件，上传中不要退出。其他场景继续由屏端播放。

| `trigger` | 自动触发条件 |
| --- | --- |
| `done` | Claude 或 Codex 连续工作至少 90 秒后从 `working` 进入 `idle`。省略 `trigger` 时使用此值。 |
| `approval` | Claude 或 Codex 每次进入 `waiting`（需要审批）时触发一次。 |
| `idle` | 两个 agent 都没有工作或等待审批时开始随机计时。状态过期会重置计时。深夜也照常播放。 |

同一场景的一个触发条件可以配置多个动作。有多个候选时随机挑选，并避开上一次为该触发条件播放的动作。任何动作播完后，自动 `idle` 至少等 300 秒，切场景也保留这段冷却。含 `approval` 或 `idle` 的场景中，`done` 和 `approval` 可在冷却期间排队，等当前动作播完再切换。只有 `done` 动作的场景沿用原来的 300 秒自动触发冷却。

在 `panel/run/` 创建空文件 `trigger-<action>` 可指定动作，例如 `trigger-wave`。`trigger-done`、`trigger-approval` 和 `trigger-idle` 可按触发条件挑选。名称相同时优先匹配动作名。程序读取后移除文件。手动触发可直接排队，跳过自动触发的状态、计时、静默时段和冷却限制。

## 登录自启

由当前用户手动运行脚本。任务使用当前账号的交互式登录会话和普通权限，下次登录开始运行。

```powershell
.\daemon\install-autostart.ps1
.\daemon\uninstall-autostart.ps1
```

安装脚本默认使用共享环境的 `pythonw.exe`，也可用 `-Python` 指定路径。卸载脚本删除登录任务。任务计划程序强制结束任务时，Windows 无法保证执行透明图层清理。

## 真机验证

常驻时只需在 `panel/` 下运行 `New-Item -ItemType File -Path .\run\trigger-wave`。等到下一个关键帧，日志应出现 `Actor wave playing locally` 和 `Actor wave returned to idle`。无需另开串口。

需要定时对照时，先正常停掉常驻程序，保留采集器。核对端口并阅读[真屏测量记录](../../docs/flicker-assessment.md)。以下测试仅使用屏上已有的待机文件，自动触发挥手，结束时恢复屏端待机。测试结束后再单独启动一个 `paneld`。

```powershell
..\.venv-panel\Scripts\python.exe -B .\daemon\measure_display.py --port COM4 --mode mixed --seconds 60
```

`baseline` 和 `tuned` 对照屏端换片，两者还需已同步的挥手文件。`actor12`、`actor24` 让底条跟随人物。`capacity` 分四段测试底条和加速的原视频，每段持续 `--seconds` 指定的时间。脚本会先核对端口、ROM 和所需屏端文件大小，遇到不匹配就退出，不上传或删除任何文件。

## 断线恢复验证

确认只有测试进程会访问面板。测试复用屏上的 `claude-corp-test.mp4`，临时运行两个使用占位绘制模块的场景。如果采集器尚未生成 `run/state.json`，测试在指定的输出目录生成自己的假状态。加 `--recovery-only` 可单独运行故障恢复测试。

```powershell
..\.venv-panel\Scripts\python.exe -B .\daemon\verify_hardware.py --output .\daemon\.validation
```
