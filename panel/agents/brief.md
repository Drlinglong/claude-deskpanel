# 份 B2：Claude Code / Codex 工作状态采集（本任务是 3 个并行任务之一，只做本简报里的事）

先读 `..\INTERFACE.md`（`agents` 字段的格式）和 `..\..\research\agents\findings.md`（libre-panel v0.9.9 的做法，含源码行号）。

**你只能写这些文件**：`collect/agents.py`、`agents/` 目录。另外两个 Codex 正在写 `collect/collector.py` 和 `daemon/`，不要碰。

## 目标
1. `collect/agents.py`：
   - `AgentWatcher` 类，提供 `start()`（起后台线程）、`snapshot() -> dict`（返回 INTERFACE.md 里的 `agents` 结构）、`stop()`。
   - 在 `127.0.0.1:47391` 起一个 HTTP 服务。只监听本机。只接受 `POST /hook/claude` 和 `POST /hook/codex`，请求体就是 hook 的原始 JSON。
   - 按事件推断状态：
     - working：用户提交、工具调用前后。
     - waiting：权限或审批请求、等待输入的通知。
     - idle：Stop 或本轮结束之后。
     - offline：会话结束，或 10 分钟无事件。
     - `tool` 取正在调用的工具名。
   - 事件字段和判定规则参照 libre-panel 的 `rust/services/src/agents.rs`，用你自己的实现，不要复制 GPL 代码原文。
   - 额度（五小时和七天）：按 libre-panel 的 `agents_usage.rs` 的思路，定时以子进程方式启动本机的 `claude` 和 `codex`，用它们自己的登录状态查询。
     - Claude 每 180 秒一次，Codex 每 60 秒一次；失败后改为 15 分钟重试。
     - **我们的代码不读取任何令牌或凭据文件**。子进程不可用、版本不够或返回缺失时，就写 `null`，不能写 0。
     - 先确认本机版本支持（`claude --version`、`codex --version`）。不支持就写进报告，不要硬做。
   - Claude 的 `cost_today_usd`：只有 statusLine 能给，本机主要用桌面版，拿不到，先恒为 `null`，在报告里说明。
   - Codex 的 `tokens_today`：取额度查询结果里的当日用量。
2. `agents/install-hooks.py` 和 `agents/uninstall-hooks.py`（**只写，不执行**，由 Claude 审核后运行）：
   - 往 `~/.claude/settings.json` 的 `hooks` 里**追加**我们的条目，不动已有的 hook 和其他键。事件至少包括 UserPromptSubmit、PreToolUse、PostToolUse、Notification、Stop、SessionStart、SessionEnd。
   - hook 命令要求：从 stdin 读 JSON，POST 到 `http://127.0.0.1:47391/hook/claude`，超时 1 秒以内，**无论成败都 exit 0 且不输出任何东西**（不能干扰 Claude Code，也不能拖慢工具调用）。本机 Windows 上 Claude Code 用 Git Bash 执行 hook 命令，`curl` 可用。
   - 给每个条目加可识别的标记（例如命令里带 `#turzx-panel`），卸载脚本只删带这个标记的条目。
   - 修改前先把原文件备份成 `settings.json.bak-turzx-<时间戳>`。写入用原子替换，保持 JSON 合法。
   - Codex：查本机 Codex CLI 0.175.0 的 hook 机制（`~/.codex/hooks.json` 还是 `config.toml` 里的 `[hooks]`，以官方文档和 libre-panel 的 `agents_setup.rs` 为准），用同样原则追加、备份、可卸载。
   - 两个脚本都支持 `--dry-run`：打印将要写入的完整内容（diff），不改文件。
3. 测试（**不要**修改真实的 `~/.claude` 和 `~/.codex`）：
   - 用临时目录模拟 HOME，跑 install、dry-run、uninstall，检查结果正确，原有条目保持不变。
   - 起 AgentWatcher，用 curl 发几条仿造的 hook JSON，看 snapshot 的状态变化是否正确。
   - 额度查询可以真跑一次，看 `claude` 和 `codex` 子进程能否返回数据。注意不要让子进程发起任何对话或消耗模型调用；具体做法参照 libre-panel 的 `skip_behaviors` 等参数。如果做不到"零消耗查询"，就停下写进报告。

## 汇报
写到 `agents/report.md`，结论先行，包括：
- install 的 `--dry-run` 输出（两份配置各自会加什么）。
- 状态判定规则表。
- 额度查询的实测结果。
- 没做到的地方。

需要判断的节点先停下写进报告。
