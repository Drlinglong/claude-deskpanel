# B2 工作状态采集

已实现 `AgentWatcher`、Claude Code 和 Codex hook 的安装及卸载脚本。临时 HOME 验证通过，两个真实配置目录均未安装或卸载 hook。实测中 Claude 的用量查询成功应答，但未提供可用额度。Codex app-server 在当前沙箱因访问拒绝退出，额度和当日 token 暂为 `null`。

## 配置

- Claude 写入 `~/.claude/settings.json`，追加 10 个事件的 hook。Codex 0.175.0 支持独立的 `$CODEX_HOME/hooks.json`，未设置 `CODEX_HOME` 时使用 `~/.codex/hooks.json`。脚本在该文件追加 8 个事件的 hook。版本源码列有 `SessionEnd` 和 `Interrupt`，未列出 `Notification`。Codex 安装后仍需通过其正常的 hook 审阅和信任流程。[Codex 官方文档](https://developers.openai.com/codex/hooks) · [0.175.0 事件列表](https://github.com/openai/codex/blob/rust-v0.175.0/codex-rs/hooks/src/lib.rs#L26-L42) · [libre-panel 配置路径](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_setup.rs#L93-L102)
- 两个脚本的 `--dry-run` 都打印写入后的完整 JSON 和统一 diff。正常写入前，已有文件按原字节备份为 `<文件名>.bak-turzx-<UTC 时间戳>`，再以同目录临时文件原子替换。重复安装不会追加重复条目。卸载按单条命令的 `#turzx-panel` 标记删除，同组的其他 hook 会保留。
- curl 从 stdin 读取原始 JSON，仅向 `127.0.0.1:47391` 发请求，传输限制为 0.8 秒，stdout 和 stderr 均重定向，命令以 0 退出。Claude 用 Git Bash，Codex 用 `commandWindows` 保留原始 stdin。除 Codex 的 `SessionEnd` 由 CLI 同步执行外，配置使用后台 hook。同步事件的 hook 超时为 1 秒。[Codex 0.175.0 的 Windows 命令与 SessionEnd 处理](https://github.com/openai/codex/blob/rust-v0.175.0/codex-rs/hooks/src/engine/discovery.rs#L652-L684)

## 状态判定

| 事件 | 状态 | 工具字段 |
| --- | --- | --- |
| `UserPromptSubmit` | `working` | 清空上一轮的工具 |
| `PreToolUse` | `working` | 记录正在调用的工具 |
| `PostToolUse`、`PostToolUseFailure`、`PostToolBatch` | `working` | 移除已完成的工具，批次结束时清空 |
| `SubagentStart`、`SubagentStop`、`PreCompact`、`PostCompact`、`TaskCreated`、`PreModelRequest`、`PostModelRequest` | `working` | 保留仍在运行的工具 |
| `PermissionRequest` | `waiting` | 有工具名时记录审批中的工具 |
| `Notification` 的类型为 `permission_prompt`、`elicitation_dialog`、`elicitation_url_dialog` 或 `agent_needs_input` | `waiting` | 保留当前工具 |
| `SessionStart`、`Stop`、`StopFailure`、`Interrupt`，或 `Notification` 的类型为 `idle_prompt` | `idle` | 清空 |
| `SessionEnd` 或连续 10 分钟无事件 | 移除该会话。该产品没有剩余会话时为 `offline` | `null` |
| 其他带会话 ID 的事件 | 仅更新已知会话的活动时间 | 保留 |

同一产品按 `waiting > working > idle` 选会话，同状态取最近活动。两个产品之间用相同规则选 `focus`。已结束会话的迟到工具事件在接下来的 10 分钟内会被忽略，新的 `SessionStart` 或 `UserPromptSubmit` 可重新启用该会话。会话 ID 只保留哈希。接收器只接受两条指定的 POST 路由，内存中保留状态所需字段。[libre-panel 参考状态转换](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents.rs#L390-L444)

## 额度实测

2026-12-11 14:50 AEDT，在当前工作区沙箱用已安装的 CLI 各查询一次。查询通过 CLI 自身的登录状态处理，采集代码没有读取令牌或凭据文件。两种查询均只发送下面列出的控制或账户读取请求，没有发送用户消息、开启模型轮次或调用模型。正常轮询间隔 Claude 为 180 秒，Codex 为 60 秒。失败改为 900 秒，缺失数值输出 `null`，明确返回的 0 会保留。

| CLI | 查询 | 本机结果 |
| --- | --- | --- |
| Claude Code `2.1.300` | `--safe-mode --no-session-persistence`，stream JSON `get_usage`，`skip_behaviors: true`。最低支持版本为 2.1.293。 | 收到成功的控制响应，未得到可用额度。五小时、七天用量及重置时间均为 `null`。 |
| Codex CLI `0.175.0` | `codex app-server` 完成 `initialize` / `initialized` 后，发送 `account/rateLimits/read` 和 `account/usage/read`。 | app-server 初始化阶段退出。复查捕获到 Windows 访问拒绝（os error 5），未收到握手响应，两项账户查询未发出。五小时、七天和 `tokens_today` 均为 `null`，真实账户数值未验证。 |

Codex 的当日 token 取本地日期对应的 `dailyUsageBuckets`；响应缺少当日桶时为 `null`。Claude 的 `cost_today_usd` 恒为 `null`，本机主要使用桌面版，当前没有可用的终端 statusLine 数据。Codex 的美元成本也按接口恒为 `null`。[libre-panel 的 CLI 查询协议](https://github.com/syntensa/libre-panel/blob/v0.9.9/rust/services/src/agents_usage.rs#L368-L475) · [Codex 0.175.0 的账户读取方法](https://github.com/openai/codex/blob/rust-v0.175.0/codex-rs/app-server-protocol/src/protocol/common.rs#L1427-L1445)

## 验证与未验证项

- 三项自动化测试通过，覆盖临时 HOME 和自定义 `CODEX_HOME`、安装及卸载的 dry-run、原始备份、去重、保留同组已有 hooks、curl 状态转换、并发工具、会话到期、焦点、错误路由和用量 0/null。10 分钟超时用缩短阈值验证。命令为 `..\.venv-panel\Scripts\python.exe -B -m unittest discover -s agents -v`。
- Codex 生成的 Windows 命令已分别通过 cmd 和 PowerShell 测试，接收器开启时收到模拟事件，关闭时也保持空输出并退出 0。Claude 生成命令的完整 Git Bash 测试未完成。本机 Git Bash 在沙箱启动时因 `CreateFileMapping` 访问拒绝退出，工具未能创建沙箱外审批请求。Claude 路由已通过模拟 curl POST 验证。
- 未在真实桌面会话验证 hook 分发。后台 hooks 按到达顺序处理，可能乱序或遗漏；超过 10 分钟没有事件的长任务也会显示为离线。

## 安装 `--dry-run` 输出

临时 HOME 的示例配置各含一个已有 hook 和一个已有设置。下方将临时目录前缀统一显示为 `<TEMP_HOME>`。

<details>
<summary>Claude Code 完整 JSON 和 diff</summary>

\`\`\`text
=== <TEMP_HOME>/.claude/settings.json ===
{
  "statusLine": {
    "type": "command",
    "command": "echo existing-status"
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "echo existing-hook"
          }
        ]
      },
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "PermissionRequest": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "SessionEnd": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "Notification": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "PostToolUseFailure": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ],
    "StopFailure": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1
          }
        ]
      }
    ]
  }
}
--- <TEMP_HOME>/.claude/settings.json
+++ <TEMP_HOME>/.claude/settings.json (after)
@@ -13,6 +13,124 @@
             "command": "echo existing-hook"
           }
         ]
+      },
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "UserPromptSubmit": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "PostToolUse": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "PermissionRequest": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "Stop": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "SessionStart": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "SessionEnd": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "Notification": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "PostToolUseFailure": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
+      }
+    ],
+    "StopFailure": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl.exe -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/claude\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1
+          }
+        ]
       }
     ]
   }
\`\`\`

</details>

<details>
<summary>Codex 完整 JSON 和 diff</summary>

\`\`\`text
=== <TEMP_HOME>/.codex/hooks.json ===
{
  "description": "Existing Codex hooks",
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "echo existing-hook"
          }
        ]
      },
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "PermissionRequest": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "SessionEnd": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": false,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ],
    "Interrupt": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
            "async": true,
            "timeout": 1,
            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
          }
        ]
      }
    ]
  }
}
--- <TEMP_HOME>/.codex/hooks.json
+++ <TEMP_HOME>/.codex/hooks.json (after)
@@ -10,6 +10,108 @@
             "command": "echo existing-hook"
           }
         ]
+      },
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "UserPromptSubmit": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "PostToolUse": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "PermissionRequest": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "Stop": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "SessionStart": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "SessionEnd": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": false,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
+      }
+    ],
+    "Interrupt": [
+      {
+        "hooks": [
+          {
+            "type": "command",
+            "command": "curl -q --silent --noproxy \"*\" --max-time 0.8 --data-binary @- \"http://127.0.0.1:47391/hook/codex\" >/dev/null 2>&1; exit 0 #turzx-panel",
+            "async": true,
+            "timeout": 1,
+            "commandWindows": "cmd.exe /d /s /c \"curl.exe -q --silent --noproxy * --max-time 0.8 --data-binary @- http://127.0.0.1:47391/hook/codex#turzx-panel >NUL 2>&1 & exit /b 0\""
+          }
+        ]
       }
     ]
   }
\`\`\`

</details>
