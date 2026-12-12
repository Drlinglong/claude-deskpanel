# 工作流与踩坑记录

给接手这个仓库的 agent（Claude、Codex 或其他）看。先读完"安全禁令"再动手。

## 1. 这个项目是什么

TURZX 8.8 寸副屏（横放 1920×480，面板原生 480×1920）上的 Claude 酱主题。官方 TURZX 软件不用。

- **背景**：面板自己循环播放存在它 U 盘里的 MP4（`/mnt/UDISK/video/claude-*.mp4`）。视频由 H3 生成人物动作，Remotion 合成整幅画面。
- **数据层**：PC 端把透明的数据层通过串口推到视频上面（CPU/GPU、时间天气、股票滚动条、Claude/Codex 工作状态）。
- **三个场景**：`dusk`（黄昏读书）、`corp`（公司大楼）、`space`（太空）。在 `panel/daemon/config.toml` 的 `scene =` 切换，守护进程会自动重读配置。

## 2. 目录

| 路径 | 内容 |
|---|---|
| `panel/revc.py` | 面板 rev C 串口协议（全帧、局部更新、播放/停止视频、上传文件） |
| `panel/collect/` | 采集程序：每秒写 `panel/run/state.json`（系统、天气、行情、agent 状态） |
| `panel/agents/` | Claude Code / Codex 钩子的安装与卸载脚本，钩子只 POST 到本机 |
| `panel/daemon/paneld.py` | 常驻程序：读 state.json，画数据层、滚动条，按需播放动作片段 |
| `panel/scenes/*.py` | 三个场景的数据层布局；`common.py` 是滚动条和 agent 状态文字 |
| `panel/make_panel_video.py` | 把 Remotion 渲染结果转成面板用的循环 MP4 |
| `h3/run_fl2va.py` | 通过本机 ComfyUI 跑 MiniMax H3 首尾帧视频 |
| `h3/grade.py` | 把 H3 片段的色调对齐到静态背景 |
| `src/` | Remotion 合成（`Dusk`、`Corp`、`Space`、`CorpWave`） |
| `scenes/`、`keyframe/` | 背景与关键帧的出图简报、参考和输出 |
| `research/` | 面板协议逆向和调研笔记 |

视频、渲染输出、`panel/run/`、商业字体（`public/fonts/*.otf`）都不进 git。视频以后放 Google Drive，链接写在 README。

## 3. 日常运行

双击桌面上的 `Claude 副屏.bat`，或者在 `panel\` 下分别运行：

```powershell
..\.venv-panel\Scripts\python collect\collector.py
..\.venv-panel\Scripts\python -B daemon\paneld.py
```

- 先关掉官方 TURZX 软件，否则串口被占。
- 日志在 `panel/run/paneld.log`。
- 手动触发挥手：在 `panel/run/` 里新建空文件 `trigger-done`。
- 环境：Python 用 `K:\MiniConda\python.exe` 建的 `.venv-panel`（本机没有 `py` 启动器），依赖见 `panel/requirements.txt`；Node 依赖 `npm ci`。

## 4. 做一段新视频的流水线

1. **关键帧**：从 Codex 出的大图（如 `scenes/corp/out/v1.png`）裁出人物区域。待机、动作都要从同一张关键帧出发。
2. **H3 生成（草稿 + 精修）**：
   - 草稿：`python h3/h3gen.py draft <864×480 关键帧> <prompt.txt> --seed N --seconds 5 --out drafts/x-sN.mp4`，一次抽 4–6 个种子，约 2 分钟一张。
   - 精修：`python h3/h3gen.py refine drafts/x-sN.pkg --key <1728×960 关键帧> --prompt <prompt.txt> --out x-master.mp4`，约 6–25 分钟。图生视频必须带 `--key`。
   - 第二个参数是 **prompt 文件路径**，不是文字。
   - 草稿以外的生成画面不超过 **1536×864**（见踩坑 H1），精修 1728×960 例外。
   - GPU 和其他 agent 共用，开跑前要玲珑同意。用完关掉 ComfyUI，释放显存。
3. **挑片**：看拼图（每 10 帧取一张），测首尾误差、与待机关键帧的误差（灰度平均绝对差，待机片段自身约 3.7，> 6 切换时会闪）。写明是哪只手、在画面哪一侧挥。
4. **调色**：待机用 `python h3/grade.py clip.mp4 public/bg-corp.png --x 0 --w 864 --side right --out public/h3/xxx-graded.mp4`；动作用 `h3/make_action.py`（裁剪、接回待机帧、调色一步完成）。
5. **合成**：`npx remotion render <Composition> out/xxx.mp4`
6. **转面板格式**：`python panel/make_panel_video.py out/xxx.mp4 panel/claude-xxx.mp4 --even --laps 5 --crf 22`（动作片段用 `--laps 1`；`--even` 的运动区域用 `--x/--w` 指到人物所在列，dusk 是 `--x 1056`）。脚本会打印丢掉的帧和起始帧。
7. **登记**：在 `config.toml` 写视频路径；待机片段要写 `[scenes.X.key]`（关键帧位置），动作写 `[scenes.X.actions.NAME]`（帧数、触发条件）。守护进程按文件大小判断是否需要重新上传。
   - **先渲染完、再改配置**。配置一改，守护进程马上重新同步，会把还没渲染完的旧文件传上去；顺序弄反了就重启守护进程。

## 5. 动作与衔接的规矩

- 动作片段**首尾都落在待机关键帧上**。守护进程用时钟推算待机播到哪一帧，等到下一个关键帧再切换（`FPS=24`、`SWITCH_LATENCY=0.1`、`REOPEN_PAUSE=0.3`）。
- 播放新视频会清空数据层。屏端换片的场景切换后要重画，仍会闪一下。corp 已改为 PC 推人物（`actor_fps = 24`）：屏只循环背景，动作由 PC 本地解码、逐帧差分推送，不换片、不闪。详见 [flicker-assessment.md](flicker-assessment.md)。
- 首尾帧锁定的循环会在接缝处减速（H3 往锚点上"刹车"），`--even` 能减轻但去不干净。
- 已定方向（借鉴 Ceria 项目）：副屏不能点，所以做**长的、连贯的循环**，不要每几秒切一个动作。做法是开放结尾的片段首尾相接，用 `MiniMaxH3AddGuide` 多帧锚点传速度，最后一段锚回第一段开头闭环。先在 corp 试。

## 6. 安全禁令

- 面板上只能新增、覆盖、删除 `claude-` 开头的文件，官方文件一律不碰。
- 不发送 `0x7D`、`0x84`、`0x83`、`0x87`，不改开机设置。
- 代码不读任何 token 或凭据文件。
- 钩子只追加、先备份、可卸载、只 POST 到 127.0.0.1、永远 `exit 0`。
- 推送 GitHub 前要玲珑审过 README 和文件清单。
- 只停止自己启动的进程。

## 7. 指挥 Codex

- 简报写清范围、输入、可改文件、完成标准、禁区，结果写进文件。
- Codex 的工作区沙箱只能写指定目录，**不能起子进程、不能弹审批**。所以 `npm ci`、`pip install`、跨目录搬移或删除、碰串口和面板的事由主 agent 在沙箱外做，简报里写"已完成，不要重做"。
- 它在沙箱里建的文件夹可能不含玲珑账号的权限（`panel/daemon/.validation/paneld-*` 就是这样，删不掉，已在 `.gitignore` 里排除），`.git` 也可能对它只读，提交由主 agent 做。

## 8. 踩坑清单

**面板协议**
- 局部更新的结束标记 `EF 69` 必须和数据一起按 249 字节切块，单独发会出错。
- `records()` 要传 `bytes`。传 2 维 numpy 数组时 `len()` 是行数，面板会一直要求重发（`needReSend`）。
- 上传大文件要分块写（250 KiB）、写超时 30 s，等 `file_rev_done` 最多 120 s，否则 `SerialTimeoutException`。
- 换场景时直接 play 新视频会回复成功但继续放旧的。要先 stop。只发 `0x79`（约 0.09 s）比 `0x79`+`0x96`（约 0.32 s）顺滑，面板会停在最后一帧，不黑屏。
- `native_pixels` 返回的数组是只读的，要 `.copy()`。

**视频**
- 循环卡顿来自接缝处的静止帧和减速，先切掉静止尾巴，再用 `--even` 均速抽帧。`--even` 的运动区域选错（dusk）会一帧都不丢。
- 换了构图（如从胸像改成半身）重新生成时，关键帧裁剪框要**配准**算出来，不能目测。半身主图里嵌回原关键帧后，H3 输出的首帧和待机关键帧仍差约 11，原因还在查。
- 挥手时肩膀不动很假：要从半身画面生成再裁胸像，提示词里不要锁身体。

**GPU 与 ComfyUI**
- H1：ComfyUI 用动态显存（DynamicVRAM / comfy-aimdo），会自己在文本编码器和主模型之间调度，**不要改它的加载方式**。慢的原因是画面大：token 越多，中间数据越多，主模型 20 GB 被挤出一部分，每步从内存搬权重，不报错只变慢。实测每步：864×480×362 帧约 20 s，1536×864×124 帧约 29 s，1344×1344×124 帧 45–130 s。
- 显存显示接近占满是动态显存的正常现象，判断是否爆显存要看共享显存（`\GPU Adapter Memory(*)\Shared Usage`）和日志里的 `Actual Resident VRAM`（需 `--verbose DEBUG`）。
- 连续跑时偶尔掉到每步 100 s 以上，同 ComfyUI issue #15484，建议的缓解是 `--vram-headroom 2`（尚未启用，要玲珑同意）。
- 跑完前两步就去 `J:\comfyui\logs\claude-turzx-start.log` 看每步耗时，明显偏慢就停。
- 玲珑要用 GPU 时：停掉生成任务，`POST /queue {"clear":true}` 和 `POST /interrupt` 清队列。

**环境**
- 本机没有 `py`，用 `K:\MiniConda\python.exe`。
- 单元测试要在 `panel\` 下跑：`..\.venv-panel\Scripts\python -B -m unittest discover -s agents`。
- 上下文压缩会丢信息：重要决定（谁升级了什么、为什么）要写进文档或记忆，别靠回忆。2026-12-11 ComfyUI 从 0.31.0 升到 0.48.0 是玲珑让 Claude 做的。

## 9. 待办

- corp 的长循环待机（开放结尾续接 + 闭环），然后 dusk、space。
- 其他场景（dusk、space、frontier、nightdesk）的动作，可沿用 corp 的 PC 推人物方式。
- 视频上传 Google Drive、README 填链接；GitHub 发布。
- 试用 turbo 版 H3（玲珑从 Civitai 下载）。

## 2026-12-12 夜班补充

- **H3 用草稿+精修两段**：`h3gen.py draft`（864×480，约 2 min/5 s）挑种子，再 `h3gen.py refine X.pkg --key <1728×960 关键帧> --prompt <txt>`（8 步，denoise 0.25）。图生视频精修必须带 `--key`，否则首尾锚定帧会被三线性放大成模糊格子。
- **上传到 ComfyUI 的关键帧按内容哈希命名**：ComfyUI 执行时才读 input 文件，同名上传会让排队中的任务读到别的场景的图。
- **动作片段**：`h3/make_action.py` 裁胸像、首尾各 6 帧渐变到待机第 0 帧、`grade.py --fixed` 调色（手臂伸进取样列会把整行压黑）。两侧都接深色面板的槽（frontier）不要逐行调色，直接缩放。
- **副屏内置存储只有约 65 MiB**，单个场景 10–14 MB。写满时上传会卡死屏，只能拔插恢复。守护进程现在上传前查空间，不够就删其他场景的 `claude-*.mp4`。
- Codex `-o reply.md` 会覆盖它自己写的 reply.md，让它把细节写进 `report.md`。
- collector 运行时 agents 测试会因端口 47391 被占而失败，与改动无关。
- 在 bash 里用 `cmd //c start` 会挂住，后台任务用 run_in_background。
- 空闲动作深夜照常播放（玲珑的要求）。

## 2026-12-12 白天补充

- **动作提示词要写时间线和收尾姿势**。挥手第二版只写了“头微微歪”，没写何时回正，模型把歪头拖到最后 4 帧才猛地转回去。第三版写明“前 3 秒挥两下，3.5 秒前手放回、头摆正、睁眼看镜头，保持起始姿势到结束”，6 张草稿的结尾全部平稳。
- **后期救不回生成出来的动作**。交叉渐变挪不动头，只会出重影；插帧放慢结尾，看起来会明显变慢、顿住。结尾不对就改提示词重抽，抽卡本来就是 T2V 流程的一部分。
- **用数字挑草稿**：每帧与待机关键帧的灰度平均差（看动作幅度和何时归位），最后 20 帧的单帧最大跳动（> 2 要警惕）。再放大看手有没有出裁切框。
- **先实测再写死**。我原来每 20 ms 轮询一次回包、确认后再等 30 ms，单次查询约 62 ms，比 24 fps 的帧时长还长，滚动条实际只有约 10 fps。Astra 改为读到完整回包立即返回（约 8 ms），并只发变化的像素，滚动条到了 60 fps。动作结束原先每秒才检查一次，会晚将近 1 秒，循环播放的动作因此重播一小段。
- **串口只能有一个写入者**。别的 agent 要上真屏，先停掉自己的守护进程；`TaskStop` 发不出 Ctrl+C，会直接结束进程，屏停在最后一帧，属正常。
- **上传卡死后留下的残件要先删掉**，再重新上传。
