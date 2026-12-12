# 份 A：副屏常驻程序（本任务是 2 个并行任务之一，只做本简报里的事）

先读 `..\INTERFACE.md` 和 `..\research\video\findings.md`（rev C 协议，含视频上传和叠加层）。你只写 `daemon/` 目录。`revc.py` 只能**加**方法，不能改已有方法的行为；要改的话写进报告，由 Claude 决定。不要碰 `collect/` 和 `scenes/`（另一个 Codex 在写 `collect/`）。

## 硬件现状
- Turing 8.8" rev C 面板，ROM `chs_88inch.dev1_rom1.90`，SoC 数据口 0525:A4A7（目前是 COM4），MCU 口 1A86:CA88（序列号 CT88INCH）。官方 TURZX 软件已退出，面板归我们独占。
- 已实测：用 `revc.Panel` 把 MP4 上传到 `/mnt/UDISK/video/claude-corp-test.mp4`，`play()` 后面板自己以 24fps 循环播放；`full()` 发 RGBA 整层、`patch()` 发差分，这层盖在视频上，alpha 半透明生效。每秒差分一次，持续 60 秒都是 `needReSend:0`，`renderCnt` 每秒涨 24 左右。

## 目标
写 `daemon/paneld.py`，一个常驻程序：
1. 读 `daemon/config.toml`（你来设计）。至少包含：
   - 当前场景名。
   - 每个场景对应的本地 MP4 路径和面板上的文件名（必须以 `claude-` 开头）。
   - 绘制模块（`scenes.<name>`，默认 `scenes.placeholder`）。
   - 亮度。
   - state.json 的路径。
2. 启动流程：
   - 找到面板（必要时先打开 MCU 口唤醒）并 HELLO。
   - 用 `size()` 查面板上的视频文件；不存在或大小不一致就上传。
   - `play(loop=True)`，然后发整层。
3. 每秒一次循环：
   - 读 state.json。读不到就用上一次的；超过 10 秒没更新时，交给绘制函数的 state 加一个 `"stale": true` 字段。
   - 调用 `render(state, time.time())`。
   - 和上一层逐像素比较 RGBA 四个通道，只发变化的像素，合并成行段。`revc.py` 里有 `records()` 可用，记录格式见 findings.md。
   - 从 `status()` 解析 `needReSend` 和 `renderCnt`。`needReSend:1` 时重发整层；`renderCnt` 连续 5 秒不涨时，判定视频停了，重新 `play` 再发整层。
4. 故障恢复：
   - 串口异常、USB 拔插、Windows 睡眠唤醒之后，自动重连并重建：播放视频、发整层。
   - 回退间隔 1→2→5→10 秒。不得崩溃退出。
5. 切换场景：
   - 支持 `paneld.py --scene <name>`。
   - 提供一个本地控制方式（你选：命名管道、localhost HTTP 或监视 config 文件），运行中可以切场景、调亮度。
6. 退出（Ctrl+C 或收到停止信号）时：
   - 发一个全透明整层，不让数据停在屏上。
   - 视频保持循环播放。不发 0x87（会冻结视频）。
7. 开机自启：只**写好**脚本 `daemon/install-autostart.ps1` 和对应的卸载脚本（任务计划程序，登录时运行，不需要管理员），**不要执行**，由玲珑决定。
8. 日志写 `run/paneld.log`，按大小轮转，上限 1MB。

## 禁区
- 不发 `0x7D` OPTIONS（会持久化改开机设置）、`0x84` 重启、`0x83` 关屏、`0x87`。
- 不删除、不覆盖面板上任何不以 `claude-` 开头的文件，`0x66` 删除命令只能用在 `claude-` 文件上。
- 不改面板开机播放设置。

## 测试（可以用真机）
- 用 `../claude-corp-test.mp4` 这个已在面板上的视频（`/mnt/UDISK/video/claude-corp-test.mp4`），加 `scenes.placeholder`。
- 没有 B 的产出时，自己写一个假的 `run/state.json` 测试。
- 至少测这几项：
  - 连续运行 10 分钟。
  - 中途杀进程再启动。
  - 运行中用 Windows 设备管理器之外的方式模拟断开（例如在代码里强制 close 串口）后自动恢复。
- 实测稳态 CPU 占用，目标是低于一个核的 3%。

## 完成标准
1. 稳定运行 10 分钟：`needReSend` 恢复有日志，视频不停。
2. 自动重连测试通过。
3. `daemon/README.md`：怎么运行、配置项说明、控制方式。

## 汇报
写到 `daemon/report.md`：结论先行，写明实测数据（CPU、每秒差分字节数、恢复次数）、没做到的地方，以及对 `revc.py` 的修改建议。遇到需要判断的节点（例如需要发禁区命令才能解决的问题）先停下写进报告。
