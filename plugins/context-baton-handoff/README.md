# Context Baton · Session Rollover & Token Saver (`context-baton-handoff`)

> 零依赖、零 API Key 的 QwenPaw SDK 1.2 长会话接力与 Token 省流插件。  
> 完整移植自开源项目 [`fatedawn/context-baton`](https://github.com/fatedawn/context-baton)（★5，v1.3.1，MIT），帮助 AI 长任务节省 **55%–97%** 上下文 Token 消耗，不丢硬约束、不丢已改文件、不泄漏密钥。

## 核心能力（4 个原生工具 + `/baton` 命令 + 系统级接力策略 Prompt）

| 工具 / 扩展 | 能力说明 |
| --- | --- |
| `baton_inspect_budget` | 运行确定性会话状态机（FSM：自动拦截 `PROCESSING`、等待用户确认 `WAITING_USER_ANSWER`、未闭合代码块与错误态），精确测算未来 N 轮切窗节省的原始与缓存加权 Token |
| `baton_seal_checkpoint` | 在落盘前自动深度脱敏 7 类凭据（PEM 私钥、URL 内嵌密码、API Key、JWT、Bearer、凭据键值对），强制执行防重复交接与 45 秒冷却护栏，生成 SHA-256 防篡改交接包 |
| `baton_verify_fidelity` | 校验交接包 SHA-256 完整性、零残余密钥泄漏，并逐项核对核心硬约束与修改文件清单是否无损保留 |
| `baton_resume_handoff` | 输出 `< 1,200` Token 的冷启动接力提示词（可选生成 Windows `.cmd/.bat` 安全的单行 CLI 交接参数） |
| `/baton` 命令 & Prompt 贡献 | `/baton status` 查看工作区累计节省 Token，`/baton latest` 快速调出最新交接包 |

## 环境要求

- **QwenPaw 版本**：`>= 2.3.1`（SDK `1.2.0`）
- **外部依赖 / API Key**：**零第三方依赖、零 API Key**

## 3 个可复现验收案例

### 案例 1：会话 FSM 安全切窗拦截与 Token 省流测算
- **输入**：先向 `baton_inspect_budget` 传入包含 `• Thinking... (esc to interrupt)` 的进行中会话日志（`current_context_tokens=48000`），再传入带空闲提示符 `❯` 的完成态会话日志（`current_context_tokens=48000, turns_remaining=15`）。
- **预期**：第一次返回 `WAIT_UNSAFE_STATE`（`safe_to_rollover=false`），第二次返回 `ROLLOVER_RECOMMENDED`，每轮上下文压缩 `97.7%`，15 轮净省 `703,500` Token。

### 案例 2：含真实格式密钥的交接自动脱敏 + 防重复切窗护栏
- **输入**：调用 `baton_seal_checkpoint`，在 `git_summary` 与 `open_risks` 中混入模拟 `sk-...` API Key、`postgres://user:pass@host` 连接串与 JWT；随后用相同 `source_session_id` 二次调用。
- **预期**：首次封存成功并记录 3 类脱敏命中，落盘的 Markdown 交接包中 0 明文密钥；第二次未传 `force_retry=true` 被护栏以 `duplicate_source_session` 拦截。

### 案例 3：交接保真度校验 + Windows 安全单行冷启动恢复
- **输入**：对案例 2 封存的 `baton_id` 调用 `baton_verify_fidelity`（核查必填约束与修改文件），再调用 `baton_resume_handoff(single_line_cli=true)`。
- **预期**：`sha256_integrity_valid=true`、`secret_leaks_found=[]`、`fidelity_score_pct=100.0`；恢复的单行 CLI 提示词不含任何换行符（`windows_cmd_safe=true`）。
