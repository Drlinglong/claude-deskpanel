# 轨道值班台 · PROJECT CODEX — THE FRONTIER

[定稿样机](out/layout-approved.png)使用示例读数。母图为 [master-dock-left.png](out/master-dock-left.png)，交付的 [1920×480 无字底图](out/strip-dock-left.png)与 [864×480 H3 关键帧](out/key-dock-left-864x480.png)按左侧 `x=0` 原像素对齐。

## 1920×480 布局

- 左侧从 `x=42` 起放 Melbourne、时间、日期、天气现况与最高/最低温。
- 中间是白龙娘和近窗。样机将底图右移 257 px，右侧在 `x=865–1015` 淡入数据区。船头和露出的骨架落在数据区之前，地球弧面在船坞后方。
- 右侧从 `x=1016` 起放两行 Agent 状态。下方按 CPU、GPU、网络三列显示负载、频率或功耗、温度、RAM/VRAM、上下行速率。硬件标签用淡紫 `#C9BCFA`，需要用户确认用琥珀 `#FAC084`。
- 行情带从 `y=428` 起贯穿全宽。ANT、NASDAQ、S&P 500、SOX、IGV、NIKKEI、KOSPI 和 TAIEX 同轨循环滚动，各自显示报价、涨跌幅和开市状态。ANT 随整条行情带滚动。

角色沿用 ZipZipPipe（胖次狐）的 [GPT 白龙娘正常比例立绘](https://github.com/HABAI182/ai-girls-atlas/blob/main/assets/zipzippipe/gpt/normal-zipzippipe-pixiv-148186519-p03.jpg)。工程制服为这张场景的新设计，美术使用条件见[项目美术许可](../../LICENSE-ART.md)。

> The approved mockup images are not included in the public repository.
