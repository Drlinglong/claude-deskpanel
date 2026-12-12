# GPT 白龙娘 · 最后一盏台灯

雨夜的工作室。测试板的绿色指示灯亮起，她从键盘前抬眼。台灯照亮人物，右侧的深蓝雨窗给时钟和监控数据留出空间。

角色原设由 **ZipZipPipe（胖次狐）** 绘制。本场景参照 [AI Girls Atlas 收录的初始设计正常比例立绘](https://github.com/HABAI182/ai-girls-atlas/blob/main/assets/zipzippipe/gpt/normal-zipzippipe-pixiv-148186519-p03.jpg)。同人场景按仓库 [美术许可](../../LICENSE-ART.md) 署名使用。

- `out/master.png` 是 ImageGen 母图，2172 × 724。
- `out/strip.png` 是 1920 × 480 副屏静帧。把右侧暗窗横向延展到 4:1，保留了人物与工作台的比例。
- `out/key-864x480.png` 是从副屏静帧左侧 `x=0` 原像素裁出的 H3 候选关键帧。后续若试做待机循环，可从轻微呼吸、眨眼和窗外雨痕开始。

## ImageGen 提示词

```text
Use case: stylized-concept. Draw a new widescreen cinematic Japanese anime still, "The Last Desk Lamp", for a 1920×480 desktop status display. Input image is ZipZipPipe's standard-proportion original GPT White Dragon Woman, the exact character visual reference. Use that character design, with adult anatomy and a mature and focused expression. Keep her long silver-white hair with lavender tones and singular swept cowlick, the two thick ivory segmented swept-up dragon horns with dark contours, lavender eyes, pointed ear, silver-white woven-knot hair clasp with a single dangling tassel, pale lavender membrane dragon wings folded behind her shoulders, and pearlescent white-lavender scaled tail curled beside her chair. Preserve the distinctive white and pale-lavender high-collared fantasy gown with silver detailing and long draped detached sleeves from the reference. Her facial proportions should read as a grown woman in her late twenties, clearly defined jaw and more narrow expressive eyes. Do not add a terminal clip, blue bows, a chibi companion, or change the dress to frilly homewear.

She is seated on the left at her desk in a quiet repair studio at night. A small circuit board has just lit a single steady green test LED. She glances up toward the viewer with a small knowing smile; shoulders relaxed, one hand at rest just beside the compact keyboard, the other naturally low. One warm task lamp highlights the hair and silver trim. Cool, deep midnight-blue glass on the right, rain streaks with two or three faint amber reflections, fading to a nearly uniform dark indigo on the far right to hold future system data. Cinematic warm/cool contrast, delicate anime linework, finely painted environment, still camera, one character.

PANORAMIC continuous full bleed canvas, maximum practical aspect ratio. Arrange subject's face at x=25%, put the figure and desk on the left of x=50%, and keep the entire right half subdued. At 3:1 output, place both horn tips around y=12–15%, eyes around y=39%, and her visible hand and keyboard around y=78%, all comfortably inside the borders. Fit her whole head, both horns, and visible hand in frame, with the top and bottom marginal zones reserved to trim if needed. Show one folded wing silhouette and the curved tail beside her. No text, overlay, title, watermark, border, or additional figures.
```

## 龙角修订

```text
Edit the supplied anime panorama of the adult GPT White Dragon Woman in a nighttime workshop. Preserve its exact design, facial expression, adult proportions, pose, details, lighting, wings, hands, keyboard, LED, and dark rain window taking up the right half. Maintain the same very wide 3:1 framing, with the right half empty for a system overlay. Repair just the ivory dragon horn on the viewer's RIGHT: its tip is cut off by the top edge in the input, so make the upper segment arc softly to the right and end visibly inside the frame, with at least 30 pixels of dark workshop ceiling above the tip. Keep it organic, segmented and swept upward like the original, with very similar length to the intact horn on the left. Leave the rest of the scene intact. No writing or framing bars.
```


## 坐姿修订（v2）

键盘前的桌沿覆盖腰部和裙摆，双手分别落在键盘和桌面上。副屏图使用与首版相同的暗窗延展方式。H3 候选关键帧取副屏图最左侧，保持像素一致。

- 母图：`out/master-v2.png`
- 1920 × 480 副屏静帧：`out/strip-v2.png`
- 864 × 480 关键帧：`out/key-v2-864x480.png`

```text
Edit the attached exact ultrawide anime workshop panorama, using it as the base. Correct one issue: the adult white dragon lady's seated pose currently reads as if her legs are splayed. Give her a natural, relaxed seated posture at the computer with her pelvis and torso aligned three-quarter toward the keyboard on the left, both knees together and pointing under the desk to the left. She looks up toward the viewer with the same expression. Natural upright back, straight uncrossed posture, no twist at the waist. The foreground workbench extends naturally in front of her lower waist and conceals the lap and legs; the picture reads as a seated MID-TORSO and shoulders portrait behind a desk. Absolutely no visible thigh, knee, lap silhouette, gap, skirt slit below the waist, or wedge of dress suggesting spread legs. Continuous modest white fabric at the waist. Her right hand at rest on the keyboard, her other forearm resting lightly on the desk, hands clean and anatomically correct. Adjust only her orientation below the neck, arm placement, chair seat and contiguous foreground desktop. Preserve the head's visual identity, mature expression, head location and scale, both COMPLETE ivory horns with top margin, knot hair ornament, pearly white hair, silver-lavender gown, visible folded dragon wing behind her shoulder, and the curved SCALED TAIL clearly behind her chair. Keep warm task lamp, PCB with single green LED, and broad rainy deep-blue window. Preserve this 3:1 ultrawide layout with the complete second half uninterrupted dark blue negative space, same right half as input; do not zoom or crop. No text, no graphics, only one character.
```


## 人物近景

参照项目 corp 场景的人物尺度重新取景，双角完整入画，人物从龙角到肩胸占据左侧。副屏版向右延展背景，人物区域保持原比例。

- 母图：`out/master-portrait.png`
- 1920 × 480 副屏图：`out/strip-portrait.png`
- 864 × 480 H3 关键帧：`out/key-portrait-864x480.png`

### ImageGen 提示词

```text
Produce a new camera take of Image 1. Change the framing substantially. The character is now in a CLOSE MEDIUM SHOT at the left, comparable to the very large head and near-camera portrait scale of Image 2. IMAGE 1 IS THE EXACT CHARACTER, OUTFIT, AND SET. IMAGE 2 is ONLY a camera framing and character scale reference; do not copy the orange-haired woman, outfit or environment. Render the silver-haired adult white dragon engineer, with the same two whole ivory segmented dragon horns, lavender eyes, white silver hair with metal knot clasp and tassel, mature face, calm direct eye contact. Put her face center at x=26–29%. The head from hair crown to chin should span at least 50% of the ENTIRE IMAGE HEIGHT; including the horns it should span roughly 64%. On a 724px-high image the horn tips are at y=20–35px, crown near y=105px, eyes near y=300px, chin near y=455px. Put shoulders and upper chest under that, and crop the body around chest or lower chest at the bottom. That much larger head and face is the dominant change. Preserve clear space between horn tips and upper border. The body cannot be seen from the waist down. An expressive close portrait with a large, crisply drawn face, clear subtle smile, softly lit skin and beautifully rendered face-framing hair. Tilt of the head and relaxed shoulders should look natural. Show the tip and membrane of a folded dragon wing if the framing allows, and let the tail naturally pass below view. No need to force the hands into a close shot. The environment on the right tells the story as before. Preserve the original character's style and identity and the cinematography of the original scene. The full seamless panoramic image should be at least as wide as the original, ideally a 3:1 aspect ratio or more. Do not zoom the entire image, change the character into a small person in an establishing shot, or crop off either horn. No title, text, dashboard graphics, logos, or bars.

The night workroom from Image 1. White-lavender high-collared gown with draped appointed sleeves. Bring the seated adult subject and the near edge of the desk toward the lens. The lamp glows behind her on the far left; a warm glancing highlight outlines her ivory horns and white hair. A small portion of the desk or a glimmer of the green test-board LED may remain along the bottom edge, but her beautiful face should take priority. Right half remains subdued midnight-blue rain-streaked windows and darker wall, as in Image 1, for unobstructed data overlays. Maintain that quiet warmth, familiarity and the original softly painted shadows.
```

