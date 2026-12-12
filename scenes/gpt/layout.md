# 深夜桌钟 · 最后一盏台灯

[定稿样机](out/layout-approved.png)使用示例读数。母图为 [master-portrait.png](out/master-portrait.png)，交付的 [1920×480 无字底图](out/strip-portrait.png)与 [864×480 H3 关键帧](out/key-portrait-864x480.png)按左侧 `x=0` 原像素对齐。样机把人物区移到右侧，关键帧保留母图的原始位置供后续视频合成。

## 1920×480 布局

- 左侧从 `x=43` 起放 Garamond 大字时间和日期，下方显示 Melbourne 天气现况与最高/最低温。
- 中间 `x=412–1018` 用细线排列 CPU、GPU、网络三行，后接 Claude、Codex 的状态。硬件行承载负载、频率或功耗、温度、RAM/VRAM 和上下行速率。
- 右侧为台灯和雨窗间的白龙娘近景。母图人物区右移 986 px，边缘在 `x=974–1210` 渐入。时间为暖白 `#F5E6D2`，标签为暖金 `#EDC99C`，需确认的状态用琥珀 `#FAC084`。
- 行情带从 `y=428` 起贯穿全宽。ANT 与 NASDAQ、S&P 500、SOX、IGV、NIKKEI、KOSPI 和 TAIEX 同轨循环滚动，各自显示报价、涨跌幅和开市状态。

角色沿用 ZipZipPipe（胖次狐）的 [GPT 白龙娘正常比例立绘](https://github.com/HABAI182/ai-girls-atlas/blob/main/assets/zipzippipe/gpt/normal-zipzippipe-pixiv-148186519-p03.jpg)，美术使用条件见[项目美术许可](../../LICENSE-ART.md)。

> The approved mockup images are not included in the public repository.
