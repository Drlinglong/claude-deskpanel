# libre-panel v0.9.9：Claude Code 与 Codex 监控调查

## 结论先行

1. **状态和工具主要来自主动安装的 hooks，不是扫描会话 JSONL。** Claude Code 还可安装 statusLine；五小时和七天用量主要通过启动本机 Claude Code / Codex 查询。没有运行 libre-panel 也可以独立实现这套机制，但需要自行接收 hooks、管理状态并与两个程序通信。[状态板入口](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L1-L13)、[用量查询](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L1-L3)
2. **“当日成本”实际是 Claude Code 的估算，不是两家的账单总额。** 它累计 statusLine 传来的 `cost.total_cost_usd` 增量；Codex 提供的是当日及当周 token 数，未找到其当日美元成本实现。[成本处理](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L297-L315)、[字段说明](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1447-L1459)
3. **隐私边界：** libre-panel 的 hook 直接发往本机 HTTP；额度查询由 Claude Code 和 Codex 使用其自身登录状态与各自服务器通信。“libre-panel 自己不读取密钥”不等于“任何凭据都不会离开本机”。底层程序访问的准确远端 URL、凭据路径及传输细节在本次查看范围内**未证实**。[程序说明](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1437-L1446)、[本机地址](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L77-L102)

范围：针对公开源码 **v0.9.9 tag** 和本机便携版文本资源做静态调查；没有运行被调查的软件或查询工具，也没有读取本机 `~/.claude`、`~/.codex`。源码压缩包下载失败，因此以下关于“未发现”的结论限于已核对的相关源码和文档，并非整个仓库的完整审计。

## 数据来源

| 展示项 | 来源与处理 |
| --- | --- |
| 工作、等待、空闲、工具 | Claude 和 Codex 的 hook JSON，经本机 HTTP POST 输入状态板。主要字段为 `hook_event_name`、`session_id`、`tool_name`、`notification_type`。`session_title` 可作会话名；并非直接取 prompt，但标题本身可能由首条 prompt 生成。[事件处理](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L390-L444)、[标题和隐私说明](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1447-L1451) |
| Claude 模型、上下文、成本 | 可选 statusLine 的 JSON：`model.display_name`、`context_window.used_percentage`、`cost.total_cost_usd`。状态栏返回给 Claude 的显示文字由服务生成。[解析](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L449-L488) |
| Claude 五小时、七天 | statusLine 可提供 `rate_limits.five_hour` / `seven_day` 的 `used_percentage`、`resets_at`；后台还会启动 Claude Code 2.1.293 及以上，使用 stream-json 的 `control_request`、`get_usage` 和 `skip_behaviors=true`，读取返回的 `rate_limits_available`、`rate_limits.*.utilization` 和 `resets_at`。正常间隔 180 秒。[statusLine](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L469-L479)、[请求与解析](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L61-L123)、[启动参数](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L368-L412) |
| Codex 五小时、七天及 token | 启动 Codex `app-server`，通过子进程 stdin/stdout 发送 `initialize`、`initialized`、`account/rateLimits/read` 和 `account/usage/read`。读取 `rateLimits`，或后备 `rateLimitsByLimitId.codex`；primary/secondary 的 `usedPercent` 和 `windowDurationMins` 中，≤360 分钟归入五小时栏，≥1440 分钟归入周栏，中间的窗口忽略。`dailyUsageBuckets` 的 `startDate` 和 `tokens` 用于今日和周累计。正常间隔 60 秒。[请求](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L414-L443)、[解析](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L124-L173)、[间隔](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L16-L19) |

用量后台查询在主题显示 `ai.*` 时进行；文档称一次只查询一个程序，失败后改为 15 分钟重试。Claude statusLine 只在有状态栏的终端会话提供数据，桌面应用和编辑器不提供这个入口。账号没有套餐额度、版本过旧、未登录或程序不可用时，额度可能缺失，不应当作 0%。[配置文档](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1426-L1446)

**成本算法：** 接收 Claude 提供的会话累计美元估算，按 session ID 记录上一次值，若当前值不小于上次则加差额，否则加当前值；首次见到会话也加其完整累计值。本地日期变更时清零当日汇总。因而中途接入会把此前的会话成本算进当天；重启后的累计和会话保留也有限，不能当作精确账单。代码没有在这一处理路径上用 token 乘价目表。[累计代码](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L157-L162)、[累计与输入](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L297-L315)、[statusLine 取值](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L455-L467)

**本地文件：** 已核对的采集路径没有读取 `~/.claude/projects/**/*.jsonl`、`~/.codex/sessions` 或价格表；不能据此断言整个产品或其启动的 Claude/Codex 子进程永远不读取这些文件。直接读写的相关配置是 `~/.claude/settings.json`、`$CODEX_HOME/hooks.json`（未设置时 `~/.codex/hooks.json`）及 libre-panel 配置目录的 `ai.json`。未在上述采集源码中看到直接读取 OAuth 凭据文件；底层程序自行使用哪些文件或系统凭据库**未证实**。[路径](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L18-L30)、[配置路径](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L93-L102)

## 状态判定

每个 `session_id` 独立维护状态，ID 先 SHA-256 再取前 12 个十六进制字符。默认新会话为 idle；事件有：[会话 ID 与状态](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L104-L113)、[初始状态](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L164-L184)

| 输入 | 判定 |
| --- | --- |
| `UserPromptSubmit`、`PreToolUse`、`PostToolUse`、`PostToolUseFailure`、`PostToolBatch`、`SubagentStart`、`SubagentStop`、`PreCompact`、`PostCompact`、`TaskCreated` | working。`PreToolUse` 保存 `tool_name` 前 40 字符；新 prompt 清除工具名。PostToolUse 不清除它，所以显示的是最近一次工具，并不保证工具仍在执行。 |
| `PermissionRequest` | waiting。 |
| `Notification` 的 `notification_type` 为 `permission_prompt`、`elicitation_dialog`、`elicitation_url_dialog`、`agent_needs_input` | waiting，含提问等，不仅是审批。`idle_prompt` 则 idle。 |
| `SessionStart`、`Stop`、`StopFailure` | idle，清除工具名；`SessionEnd` 删除会话。 |

上表是状态板能识别的事件，默认安装的 hook 列表较短：Claude 注册 10 项，Codex 注册 7 项，Codex 默认没有 `Notification` 和 `SessionEnd`；不能假设每个可识别事件都已注册。[事件集合](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L26-L66)、[状态转换](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L390-L444)

最近一次事件或 statusLine 超过 **15 分钟**，working 在展示时视为 idle；waiting 超过 **2 小时**视为 idle；超过 **6 小时**没有消息的会话移除。多会话按 waiting > working > idle 排序，同状态按最近进入状态排序；没有会话为 off。因此 off 是“没有被保留的已知会话”，不是可靠的进程存活检测。超时是启发式，长时间运行工具可能被误判。[阈值](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L67-L81)、[排序和过期](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L264-L295)、[off](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L554-L565)

## 传输与独立实现

设置生成的命令把 hook 的 stdin 通过 `curl`/Windows `curl.exe --data-binary @-` POST 到 `http://127.0.0.1:<port>/api/ai/hook?agent=...&key=...`；Claude statusLine 同理发到 `/api/ai/status`，响应文本用于显示。hook 为异步，命令自身限制两秒，statusLine 限制一秒。端口可能变化，key 是 libre-panel 自己生成的本地密钥，不是 OAuth 令牌。[命令与 key](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L49-L66)、[HTTP 命令](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L77-L91)、[异步注册](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L118-L145)

接收后的 `Board` 是进程内 mutex 管理的内存状态，生成 `ai.claude.*`、`ai.codex.*` 读数供主题使用；后台向官方程序询问额度使用子进程标准输入输出管道。已核对的这一条采集到渲染链没有要求通过共享状态文件或远端 HTTP 转发。Lumen 的 AI 卡在 working 或 waiting 时可自动出现；其他界面可根据状态字段自行切换。[内存板](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L238-L252)、[读数](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L554-L577)、[进程管道](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L290-L315)、[卡片行为](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1400-L1408)

独立程序可以自己接收上述事件并实现同样的状态机，也可以自己调用两种本地用量协议，不需要启动 libre-panel。要复用 Claude 状态栏数据，必须处理用户已有 statusLine 的冲突；不能假设两个命令会自动并存。若直接复制或改写 GPL-3.0 源码，应自行核对适用的许可义务；单独实现协议与具体分发方式的法律后果不在本次代码核实范围内。[Claude 安装条件](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L264-L285)、[许可证](https://github.com/syntensa/libre-panel/blob/v0.9.9/LICENSE)

## 配置、清理与安全

- AI activity 默认关闭；启用并通过设置为各程序执行 Set up 后写入 hooks。Claude statusLine 是可选项，且已有用户 statusLine 时不覆盖。Codex 使用 `hooks.json`，文档说需在 Codex 中信任 hook。[操作说明](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1409-L1423)、[配置计划](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L264-L285)
- 首次修改既有设置文件时，旁边保存 `.libre-panel.bak`；明确执行 Remove 时删除带 `/api/ai/` 标记的 hook 组及其自己的 statusLine，保留其他配置。识别单位是 hook **组**：如果用户后来把自己的 hook 放进带标记的同一组，整个组会被移除。[备份](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L234-L250)、[移除实现](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L104-L116)、[清理](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L147-L168)
- **卸载时自动清理：未证实。** 文档证明有显式 Remove，并不证明删除便携版目录或运行卸载程序会自动执行它；备份及 `ai.json` 是否随卸载清除也未证实。若服务不运行，已安装 curl hooks 仍会被调用，只是本机请求失败。[文档](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1417-L1423)
- 本机 AI key 存于 `ai.json`，也出现在配置的命令 URL 查询串中；Unix 创建时指定 0600，Windows 等效访问控制在已查代码中**未证实**。hook 发送的是程序提供的完整事件 JSON，不能因为状态板只提取少数字段就认为传输中没有 prompt 或工具参数；状态板保留的标题也可能敏感。[key 写入](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L49-L66)、[原始 stdin](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L84-L91)、[标题警告](https://github.com/syntensa/libre-panel/blob/v0.9.9/docs/CONFIGURATION.md#L1447-L1451)
- Claude 用量子进程会移除 `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` 等环境变量，再设置禁用遥测、错误报告和自动更新的变量；这影响该子进程的环境，使其可以进行用量查询，不应理解为完全离线。[环境处理](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L231-L255)
