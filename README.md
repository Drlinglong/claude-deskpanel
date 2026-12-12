# Claude-chan TURZX side-screen themes

Claude-chan and GPT-chan themes for a TURZX 8.8-inch 1920 × 480 side screen. The panel loops an H3 background video while the Windows PC draws a live data layer over it: CPU and GPU load, the time, weather, a market or rocket-launch ticker, and what Claude Code and Codex are doing right now. In the lobby scene the PC also plays the character, so she can wave when an agent finishes, point at the screen when one needs approval, and stretch or yawn when nothing is happening.

![Lobby scene: Claude-chan waves while the data wall and ticker keep running](docs/media/preview-corp.gif)

<sub>Rendered offline from the same video, layer and ticker the panel shows (`panel/record_preview.py`); the clock and numbers are a frozen snapshot.</sub>

## Scenes

| Scene | Character | Data |
| --- | --- | --- |
| `corp` lobby | Claude-chan, waist-up, five actions | system stats, time, weather, agent status, market ticker |
| `dusk` hillside | Claude-chan at sunset | system stats, weather, sunrise, sunset and moon-phase ticker |
| `space` | Claude-chan in orbit | system stats, rocket-launch ticker |
| `frontier` orbital dock | GPT-chan | system stats, weather, agent status, rocket-launch ticker |
| `nightdesk` desk lamp | GPT-chan | system stats, weather, agent status, market ticker |

## How it works

The collector writes `panel/run/state.json` every second, and the daemon reads it to update the overlay. The panel's own player loops the background; the daemon sends only the pixels that changed over the serial port, about 60 updates a second for the ticker and 24 for the character in the lobby scene.

## Folder layout

- `h3/` — H3 video tools, prompts and inputs.
- `keyframe/` — Key frame references and image outputs.
- `panel/` — Panel driver, daemon, data collector and overlay scenes.
- `public/` — Background images and third-party fonts used by Remotion.
- `research/` — Panel protocol and project research notes.
- `scenes/` — Scene briefs, art references and image outputs.
- `src/` — Remotion compositions and shared layout code.

## Setup and run

From the repository root in Windows PowerShell, with Node.js and Python 3.13 installed:

```powershell
npm ci
py -3.13 -m venv .venv-panel
.\.venv-panel\Scripts\python.exe -m pip install -r .\panel\requirements.txt
```

The fonts are not included, because they are commercial and cannot be redistributed. Put your own copies of Garamond 3 LT Std (`Garamond3LTStd.otf`) and Helvetica Neue LT Pro Light, Roman and Medium (`HelveticaNeueLTPro-Lt.otf`, `-Roman.otf`, `-Md.otf`) in `public/fonts/`, or change the file names in `src/Mock.tsx` and `panel/scenes/common.py` to fonts you have.

Place the scene MP4s at the `video` paths in `panel/daemon/config.toml`. Use the panel's native 480 × 1920 orientation for those files. Close the official TURZX software so the daemon can use the serial port. From the repository root, run these commands in separate PowerShell windows:

```powershell
.\.venv-panel\Scripts\python.exe .\panel\collect\collector.py
.\.venv-panel\Scripts\python.exe -B .\panel\daemon\paneld.py
```

Weather and the sunrise, sunset and moon times default to Melbourne. To use your own city, copy `panel/collect/location.example.toml` to `panel/collect/location.toml` and edit it (git ignores that file).

Edit `panel/daemon/config.toml` to set the scene and brightness. Press Ctrl+C to stop either process. See the [collector guide](panel/collect/README.md) and [daemon guide](panel/daemon/README.md) for details.

## Videos
- [Phone recording of the real panel](https://drive.google.com/open?id=1w3p1l4r9Xkx67ukyK6-NOvJ_LLkjbBd3) (16 s, lobby scene; she waves halfway through).
- [All videos](https://drive.google.com/open?id=1H9Sa1brFEcx-5baevXT6b1OPXHe49Hhm): the recording, the offline preview, and `panel-files/`, the scene loops and lobby actions the daemon uploads. Put those in `panel/` to run the scenes as they are.

## Credits and licence

Code is licensed under the [MIT licence](LICENSE). Character art and videos are licensed under [CC BY-NC-SA 4.0](LICENSE-ART.md).

Character design: **ZipZipPipe（胖次狐）** (https://space.bilibili.com/4168597), shared for derivative works under CC BY-NC-SA 4.0. The character art and videos here are derivatives and are likewise licensed CC BY-NC-SA 4.0: credit the author, no commercial use, share alike.

This is a fan project, not affiliated with or endorsed by Anthropic, OpenAI or TURZX.
