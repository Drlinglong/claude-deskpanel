玲珑，B2 的 `AgentWatcher`、hook 安装和卸载脚本已实现。3 项自动化测试通过，覆盖临时 HOME 配置变更、curl 状态转换和额度缺失值。真实 Claude 和 Codex 配置均未修改。

Claude 的只读查询成功应答，但未提供额度。Codex app-server 在沙箱内初始化时遇到访问拒绝，额度和当日 token 实测均为 `null`。两次探测均未发起模型调用。

Claude 的 Git Bash 端到端测试因沙箱启动限制未完成，沙箱外审批请求未能创建。Claude 的 HTTP 接收链路已用模拟事件验证。两份完整 dry-run 输出、状态规则和实测细节见 [B2 报告](J:/claude-backdrops/lab/turzx/panel/agents/report.md)。