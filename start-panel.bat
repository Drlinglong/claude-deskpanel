@echo off
rem Start the Claude side-screen data layer (J:\claude-deskpanel).
rem Close the official TURZX app first. Close the two windows to stop.
cd /d J:\claude-deskpanel\panel
start "Claude panel - collector" /min cmd /k "..\.venv-panel\Scripts\python.exe collect\collector.py"
start "Claude panel - daemon" /min cmd /k "..\.venv-panel\Scripts\python.exe -B daemon\paneld.py"
