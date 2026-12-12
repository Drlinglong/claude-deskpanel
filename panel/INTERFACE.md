# 副屏程序的共用接口（A、B、C 三份共同遵守）

目录：`J:\claude-deskpanel\panel\`。Python 3.13 虚拟环境：`..\.venv-panel`（已装 pyserial、pillow、numpy，可以再加依赖，但要写进 `requirements.txt`）。

- `revc.py`：已经能用的 rev C 驱动（作者 Claude，已上真机验证）。功能：HELLO、亮度、整层 `full()`（RGBA，alpha 有效）、`records()`/`patch()` 差分（已修 EF69 分块 bug）、`status()`、`space()`、`listdir()`、`size()`、`upload()`、`stop_media()`、`play()`。协议资料见 `../research/video/findings.md`。
- `collect/`：份 B，数据采集。
- `daemon/`：份 A，屏幕常驻程序。
- `scenes/`：份 C（Claude 负责），图层绘制。
- `run/`：运行时文件，不进 git。

## 状态文件 `run/state.json`
B 每秒原子写一次（先写临时文件再 rename），A 只读。任何读不到的值写 `null`，不要省略键。
```json
{
  "ts": 1765432100.0,
  "sys": {
    "cpu": {"load": 42.0, "temp_c": 61.0, "clock_mhz": 4800, "power_w": 88.0},
    "gpu": {"load": 67.0, "temp_c": 58.0, "clock_mhz": 2600, "power_w": 210.0, "vram_pct": 31.0, "name": "RTX 5090"},
    "ram_pct": 54.0,
    "net": {"up_bps": 12000, "down_bps": 1400000}
  },
  "weather": {"place": "Melbourne", "temp_c": 14.2, "feels_c": 12.0, "code": 3, "text": "Cloudy",
              "wind_kmh": 22, "hi_c": 19, "lo_c": 9, "is_day": true, "updated": 1765432000.0},
  "quotes": [
    {"sym": "ANT", "label": "ANT", "price": 116.2, "prev": 118.47, "chg_pct": -1.92, "ccy": "USD",
     "market_open": false, "updated": 1765432000.0}
  ],
  "agents": null
}
```
### `agents`（份 B2 实现；B 先写 `null`，集成后由 `collect/agents.py` 的 `snapshot()` 提供）
```json
"agents": {
  "updated": 1765432100.0,
  "claude": {
    "state": "working",            // working | waiting | idle | offline
    "tool": "Bash",                // 正在调用的工具名，没有时 null
    "since": 1765432090.0,         // 进入当前 state 的时间
    "sessions": 2,                 // 最近 10 分钟有事件的会话数
    "cost_today_usd": 3.42,        // 拿不到时 null
    "five_hour_pct": 37.0, "five_hour_resets": 1765440000.0,
    "seven_day_pct": 12.0, "seven_day_resets": 1765900000.0
  },
  "codex": { "...": "同上结构；cost_today_usd 恒为 null，另加 tokens_today" },
  "focus": "claude"                // 现在最该显示谁：waiting 优先，其次 working，再次最近活动；都没有时 null
}
```

## 绘制函数 `scenes/<name>.py`
`render(state: dict, t: float) -> PIL.Image.Image`，返回 1920×480 RGBA 横屏图层。A=0 处透出屏幕自己在播的视频。`t` 是 time.time()。A 每秒调用一次，把结果和上一层做差分后发出去。占位实现是 `scenes/placeholder.py`。
