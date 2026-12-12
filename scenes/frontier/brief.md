# PROJECT CODEX — THE FRONTIER

近地轨道工程站的交接时刻。观众走进控制甲板，白龙娘刚完成一项工程任务，扶着控制台转身打招呼。舷窗外是地球的蓝色弧线、太阳能阵列和正在装配的星舰。

角色参考为 ZipZipPipe（胖次狐）的 [GPT 白龙娘正常比例立绘](https://github.com/HABAI182/ai-girls-atlas/blob/main/assets/zipzippipe/gpt/normal-zipzippipe-pixiv-148186519-p03.jpg)。工程师制服是本场景的新设计。场景按仓库 [美术许可](../../LICENSE-ART.md) 署名使用。

- `out/master.png` 保存 ImageGen 母图，2172 × 724。
- `out/strip.png` 是 1920 × 480 副屏版。仅延展源图最右侧舱壁区域，人物、地球和舰体保持比例。
- `out/key-864x480.png` 是副屏版左侧从 `x=0` 原像素裁出的 H3 候选关键帧。

## ImageGen 提示词

```text
Use case: stylized-concept. Paint a high-finish cinematic Japanese sci-fi anime environment and character key visual, concept title PROJECT CODEX — THE FRONTIER. Reference image is ZipZipPipe's original normal-proportion GPT White Dragon Woman, and is the exact identity reference for the one foreground engineer. Represent her as an unmistakably adult woman around 30, with the same long silver-white hair with lavender underlayers and single swept cowlick, lavender eyes, pointed ear, symmetrical thick swept segmented ivory horns, white-metal woven-knot clip and tassel, pale lavender folded membrane wings, and pearlescent silver-lilac scaled dragon tail. Translate her gown into original elegant practical orbital engineer workwear: tailored platinum-white high-collared utility jacket, shaped graphite joint panels and straight charcoal engineering trousers, fine pale lilac seams and a few desaturated teal indicators. Technical woven fabric, functional construction, understated styling. Keep the dragon anatomy visible and integrated with the tailoring. No handheld props. She stands with an easy, grounded professional posture next to an angled engineering console, one palm resting casually on its edge with correct relaxed fingers. She turns her shoulders a little toward the arriving viewer and meets their eyes with a genuinely relaxed, slightly self-assured smile, as if she has just completed a difficult commissioning milestone.

Camera is the human viewer entering the station's immense operations deck, standing eye level at a realistic distance, with layered foreground, midground and far space. Interior of a credible large future near-Earth orbital station, both shipyard, compute center and scientific lab: clean silver-white aluminum columns and trusses, graphite grey composites, laminated observation glazing, discrete desaturated teal lighting, server cabinets and compact maintenance robots in quiet side bays and an engineer workstation behind her. Beyond the massive panoramic window, frame Earth's luminous curved blue limb and cloud decks, a coordinated black-blue solar panel array, far orbit industry, and one distinctive uncompleted starship held in a colossal open truss slipway with visible ribs and cranes, centered in the center-right of the window; well spaced and unambiguous. Physically motivated sunlight streams in from upper left of the window, painterly soft shadows, bright cool daylight with a restrained warmer reflection, clearly legible metal and glass materials. Hopeful ambitious hard sci-fi. Think of a real industrial workplace with calm confidence, visibly still building. Scale and depth without visual clutter. Fine hair strands, detailed and restrained Japanese theatrical animation art, realistic material painting, coherent color grade and clear hierarchy.

Very wide 3:1 cinematic panoramic art, full bleed. Engineer is clearly in the left third, head at approximately x=25%, medium shot framed from waist or hips up, a single complete gorgeous standing figure. Compose for an optional 4:1 center crop: y=14% to 86% is the action-safe band. Both horn tips within y=15–20%, eyes around y=37%, console hand around y=67–76%, ship silhouette and Earth's distinctive limb inside that same band. Do not place her horns or hands near image boundaries. Folded wings, the scaled tail curves into view behind her hip, separated spatially from her hands. Big exterior vista between x=41% and x=79%, subdued blue and charcoal glazing and architecture in the far-right quarter with no bright objects there so white sensor data can be added later. Natural asymmetrical composition, no borders, no text, no title card, no HUD pasted over the window, no watermark.
```


## 人物近景

参照项目 corp 场景的人物尺度重新取景，双角完整入画，人物从龙角到肩胸占据左侧。副屏版向右延展背景，人物区域保持原比例。

- 母图：`out/master-portrait.png`
- 1920 × 480 副屏图：`out/strip-portrait.png`
- 864 × 480 H3 关键帧：`out/key-portrait-864x480.png`

### ImageGen 提示词

```text
Produce a new camera take of Image 1. Change the framing substantially. The character is now in a CLOSE MEDIUM SHOT at the left, comparable to the very large head and near-camera portrait scale of Image 2. IMAGE 1 IS THE EXACT CHARACTER, OUTFIT, AND SET. IMAGE 2 is ONLY a camera framing and character scale reference; do not copy the orange-haired woman, outfit or environment. Render the silver-haired adult white dragon engineer, with the same two whole ivory segmented dragon horns, lavender eyes, white silver hair with metal knot clasp and tassel, mature face, calm direct eye contact. Put her face center at x=26–29%. The head from hair crown to chin should span at least 50% of the ENTIRE IMAGE HEIGHT; including the horns it should span roughly 64%. On a 724px-high image the horn tips are at y=20–35px, crown near y=105px, eyes near y=300px, chin near y=455px. Put shoulders and upper chest under that, and crop the body around chest or lower chest at the bottom. That much larger head and face is the dominant change. Preserve clear space between horn tips and upper border. The body cannot be seen from the waist down. An expressive close portrait with a large, crisply drawn face, clear subtle smile, softly lit skin and beautifully rendered face-framing hair. Tilt of the head and relaxed shoulders should look natural. Show the tip and membrane of a folded dragon wing if the framing allows, and let the tail naturally pass below view. No need to force the hands into a close shot. The environment on the right tells the story as before. Preserve the original character's style and identity and the cinematography of the original scene. The full seamless panoramic image should be at least as wide as the original, ideally a 3:1 aspect ratio or more. Do not zoom the entire image, change the character into a small person in an establishing shot, or crop off either horn. No title, text, dashboard graphics, logos, or bars.

The sunlit orbital shipyard from Image 1. Tailored silver-white engineering jacket and graphite collar with restrained teal and lilac details. The adult engineer is standing close to the viewer, shoulders angled toward the control console and head turned to meet the viewer. Camera at her eye level. Keep the giant observation window center-right with Earth's blue curved limb and a clearly recognizable uncompleted starship inside an open rail-framed dock. The solar array stays visible above the ship as room allows. Provide a quiet darker section of silvery blue-grey cabin wall on the far right, available for data overlay. Keep the soft physically motivated sunlight and hopeful industrial scale, without shifting visual attention away from her face in the left half.
```

### 轨道站龙角补全

```text
Make one small local edit to this exact panoramic anime scene, preserving the existing 3:1 camera shot, face size and lighting exactly. Repair the cropped horn on the viewer's RIGHT, above the white knot hair clip. The horn's tip currently cuts through the very top edge. Edit only the upper horn segment and immediately adjacent station ceiling. Curve the tip outward gently to the right so the complete horn tip has about 20 pixels of empty background above it, the same margin as the existing intact horn on the left. Preserve the matching organic segmented ivory design. Leave both the face and the position of the head absolutely unchanged, and preserve the uniform, thin hair strands, folded wing, orbital dock, starship, Earth's blue limb, and all framing. No zoom out or other changes.
```


## 人物近景第二版

略退镜头并收窄面部轮廓。人物近景继续使用银白工程制服，舷窗保留地球、太阳能阵列和在建舰体。4:1 副屏图沿用右侧舱壁扩展的做法。

- 母图：`out/master-portrait-v2.png`
- 1920 × 480 副屏图：`out/strip-portrait-v2.png`
- 864 × 480 H3 关键帧：`out/key-portrait-v2-864x480.png`

```text
Create a fresh alternative take of PROJECT CODEX — THE FRONTIER, a theatrical Japanese sci-fi anime illustration. Input 1 is the previous close-up in the exact orbital station set, lighting, and uniform to use as continuity; input 2 is ZipZipPipe's original adult GPT White Dragon Woman to match identity: segmented ivory dragon horns, silver-white long hair, single swept cowlick, lilac eyes, subtle pointed ears, silver braided-knot clasp and tassel, pale violet folded dragon wing. User wants her face to look a little smaller and more refined than Input 1. The new portrait's head from hair crown to chin is approximately 80 percent of its height in Input 1, and her face silhouette is narrower and a little tapered, with quieter eyes, a gently delineated jawline and natural chin. Keep a mature relaxed adult character and a naturally small smile, recognizably the same White Dragon Woman. Slight three-quarter facial angle, looking toward the arriving viewer, with visible perspective between near and far cheek. Both horn tips fully visible and generously separated from top edge. Retain the tailored silver-white and graphite engineering uniform from Input 1, with lilac seam details. The new camera framing is a natural shoulder and upper torso portrait, framed from mid-chest. At a reference height of 724 pixels: hair crown at about y=145, eyes around y=330, chin around y=465, with the uniform shown from the collar down to mid-chest, horn tips at y=45–65. Keep face center about x=25%, character dominant on the left side. Human standing eye-level perspective, no extreme close-up lens or tilting head toward camera. The immense station windows across the center and center-right still clearly show a blue curved Earth, solar array, and half-assembled starship in a skeletal dock. Clean, optimistic orbital industry, bright grazing sunlight. Darker flat graphite bulkhead at far right for future status graphics. Full-bleed 3:1 panorama, no printed title, graphics or watermark.
```


## 人物近景第三版

以正常比例白龙娘立绘为准调整神态和五官。眼神更明亮，减弱眼妆感，下半张脸更柔和，人物在副屏上的取景尺度沿用上一版。

- 母图 `out/master-portrait-v3.png`
- 1920 × 480 副屏图 `out/strip-portrait-v3.png`
- 864 × 480 H3 关键帧 `out/key-portrait-v3-864x480.png`

```text
Make a fresh facial refinement of the woman in the supplied 3:1 orbital-engineering panorama. Input 1 is the exact orbital shot and outfit to preserve. Input 2 is the reference for the facial design: ZipZipPipe's normal-proportion GPT White Dragon Woman. The engineer in input 1 currently looks more mature than the original artwork, with a long narrow face, low half-lidded eyes and a knowing smile. Draw her as a youthful young ADULT woman around age 20–22, following the specific visual qualities in input 2: a slightly shorter lower face, soft clean cheek and jaw transition, petite softly rounded chin, clear lilac eyes with a little more openness and alertness but restrained anime eye size, fine understated brows, small nose and a relaxed mild almost-neutral smile. Give her the quiet alert expression of a young engineer proud of her first commissioning job. Keep her at EXACTLY the same head scale in the panorama; do not make the face occupy a larger area or widen it. No glamour makeup or heavy eyelashes. This is a normal-proportion adult anime character, not a child, not a chibi, not school-themed. Preserve the recognizable original framing, fixed camera, exact horn-on-the-left and horn-on-the-right framing with both tips uncut, long silver-white hair, single cowlick, pointed ears, silver knot-and-tassel at the temple, folded lavender dragon wing, and the silver-gray high-collared professional engineering jacket. Keep the full widescreen canvas and all the existing orbital shipyard details and graphite bulkhead on the right. Make only the age impression and expression of her face change perceptibly; no other characters, text or graphics.
```


## 将船坞移入近窗

把在建星舰移到人物旁边的窗格。副屏样机在数据区之前即可看见船头、部分骨架和吊架，地球弧面留在后方。

- 母图 `out/master-dock-left.png`
- 1920 × 480 副屏底图 `out/strip-dock-left.png`
- 864 × 480 H3 关键帧 `out/key-dock-left-864x480.png`

```text
Edit the provided exact 2172x724 anime panorama PROJECT CODEX — THE FRONTIER. One purpose only: bring the unmistakable partially constructed spaceship and its truss berth LEFT into the window immediately alongside the white-haired engineer. Keep her exact current young adult face, expression, silhouette, uniform, two complete horns, actual scale and placement, wing, lighting and the full width and height of the composition. Keep all indoor elements and right bulkhead. Move only objects visible OUTSIDE the window. In the input the incomplete vessel begins too far to the right, near x=1130. In the output its sharply recognizable silver prow should begin near x=790 (36–37% of the full image) and point to the left, just beyond the engineer's rightmost loose strands. Its first two exposed circular ribs, a short section of trussed cradle, and the nearest small yellow gantry should be clearly visible between x=810 and x=1000 (37–46%) with high enough contrast that a viewer instantly sees a ship in a dock. Put the ship visually around y=285–400 (39–55% of image height), well above shoulder height and in a true window, with the window mullions correctly occluding it where applicable, even if it means routing it naturally into the narrow pane between the engineer's hair and the diagonal mullion. Ensure its nose and some hull are unmistakable BEFORE x=1000. The rest of the incomplete ship and its support structure extend to the right, ending around x=1430–1500. Preserve a substantial visible blue Earth arc and white clouds behind the ship and the orbital solar arrays high in the window behind it; station and planet stay at the existing perspective and lighting. Do not redraw any part of the engineer, do not shift or rescale the whole scene, do not change facial features, color grading, uniform or camera. Seamless scenery, no typography, no interface.
```

