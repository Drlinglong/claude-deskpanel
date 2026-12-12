`paneld.py` 已完成，真机连续运行 **10 分钟**。CPU 平均占单核 **0.85%**，差分流量平均 **3.44 kB/s**。稳态期间视频约 24 fps，未触发重发或重连。

故障注入验证了强杀后重启、`needReSend:1` 后重发整层，以及强制关闭 COM4 后约 **1.37 秒**自动恢复。正常退出时，面板确认收到全透明层，视频继续循环。

登录自启和卸载脚本已写好，尚未执行。实际 USB 拔插、Windows 睡眠唤醒和新视频上传未做真机测试。

[运行与配置说明](J:/claude-backdrops/lab/turzx/panel/daemon/README.md) · [实测报告与 `revc.py` 建议](J:/claude-backdrops/lab/turzx/panel/daemon/report.md)