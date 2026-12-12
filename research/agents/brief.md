# 任务：查清 libre-panel 怎么监控 Claude Code 和 Codex（读开源代码，中文汇报）

仓库：https://github.com/syntensa/libre-panel （GPL-3.0）。另外本机已解压它的 v0.9.9 Windows 便携版，在 `J:\DevTools\libre-panel\app`，只读，可以看里面的 share/、plugin-host/ 等文本资源。

它的 README 说 "Agents" 主题和 "AI activity" 模块能显示：Claude Code 和 Codex 当前是在工作、等待审批还是空闲；正在调用的工具；当日成本；五小时和七天额度用量；并能按 agent 活动自动切换界面。

我们想在自己的副屏程序里复用同样的数据。请查清：

1. **数据来源**，每一项分别说明：
   - 读哪些本地文件，例如 `~/.claude/projects/**/*.jsonl` 会话记录、`~/.claude` 下的其他文件、`~/.codex/sessions`。
   - 是否往 `~/.claude/settings.json` 或 Codex 配置里安装 hook 或 statusline。
   - 是否调用网络接口（哪个 URL），是否读取 OAuth 令牌或凭据文件（哪个路径）。
   - 当日成本怎么算：是用价目表乘以 token 数，还是取接口返回值。
   - 五小时和七天额度从哪来。
2. **"工作 / 等待审批 / 空闲"怎么判定**，用到的字段和阈值。
3. 状态怎么从采集端传给渲染端：文件、管道还是 HTTP。我们能否不运行 libre-panel，只照它的做法独立实现？
4. **隐私与安全**：它会动用户哪些配置；卸载时会不会清理；令牌是否离开本机。

## 输出
写到 `findings.md`，结论先行，每条注明出处（源码文件加行号的链接）。不确定的标"未证实"。只读，不要运行任何程序，不要读取本机 `~/.claude` 或 `~/.codex` 里的任何文件。
