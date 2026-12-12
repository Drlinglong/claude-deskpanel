Libre Panel doctor report — 2026-12-11 14:09
libre-panel 0.9.9 (Rust), Windows 11 (AMD64)
panel: turing-8.8 — Turing 8.8"

[INFO] environment
       Rust build, engine here
[INFO] temperature and power readings
       LibreHardwareMonitor does not answer at http://127.0.0.1:8085/data.json. No CPU or GPU temperature or power readings. On Windows these come from LibreHardwareMonitor: run it as administrator and turn on Options -> Remote Web Server -> Run (Libre Panel then reads http://127.0.0.1:8085/data.json).
[INFO] find and open a USB panel (VID 1CBE)
       no Turing/TURZX USB panel found. Is it plugged in, and is the TURZX app closed? (it holds the device exclusively)
[  OK] find and open a USB serial panel (virtual COM port)
       Turing 8.8"
[INFO] noted as the panel was opened
       the panel on COM4 calls itself "chs_88inch.dev1_rom1.90"
[SKIP] test card, landscape
       not checked (no questions asked)
[SKIP] test card, portrait
       not checked (no questions asked)
[SKIP] hidden edges (ruler)
       not measured (no questions asked)
[SKIP] brightness
       not checked (no questions asked)
[  OK] speed (60 full frames)
       5 ms per frame = 207.2 fps, worst 248 ms, RGB565 61 KB
[  OK] close and reconnect

RESULT: no problems found, but the visual checks were skipped
