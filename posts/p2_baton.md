# 【插件分享】Context Baton · 长会话上下文接力棒：帮 QwenPaw 长任务省下 55%–97% Token，不丢约束不泄密

跑复杂编程或调研长任务时，聊天上下文一旦涨到 30K–80K Token，不仅每轮都在重复烧大量 Token，模型还容易遗忘早期硬约束、陷入越改越乱的退化循环；而手工开新窗口复制总结，又常常忘带修改文件清单、或者不小心把聊天里的 API Key/数据库密码粘进交接文档。

我将 GitHub 上 5 星开源项目 [`fatedawn/context-baton`](https://github.com/fatedawn/context-baton)（v1.3.1，MIT）的核心状态机、安全护栏与省流模型完整移植到了 **QwenPaw SDK 1.2**，打造了零依赖、零 API Key 的 `context-baton-handoff` 插件。

## 核心功能（4 个原生工具 + `/baton` 命令 + 系统级接力策略 Prompt）

- **`baton_inspect_budget`**：运行移植自 `session-fsm.mjs` 的确定性会话状态机（自动识别并拦截 `PROCESSING` 运行中、`WAITING_USER_ANSWER` 等确认、未闭合代码块、错误态），并在安全空闲态下精确测算未来 N 轮切窗可节省的原始与缓存加权 Token。
- **`baton_seal_checkpoint`**：封存交接包前自动深度脱敏 **7 类高危凭据**（PEM 私钥、URL 内嵌账密、主流 API Key、JWT、Bearer Token、配置键值对），强制执行**防重复交接**与 **45s 冷却护栏**，落盘为 SHA-256 防篡改交接包。
- **`baton_verify_fidelity`**：切换会话前一键体检：校验 SHA-256 完整性、确认 `0` 残余明文密钥泄漏，并逐条核对必填硬约束与修改文件清单是否无损保留。
- **`baton_resume_handoff`**：恢复 `< 1,200 Token` 紧凑冷启动接力提示词，支持折叠为 Windows `.cmd/.bat` 安全的单行 CLI 启动参数。
- **`/baton status` / `/baton latest`**：随时查看工作区累计省流 Token 与最新交接包。

## 3 个可复现验收案例

1. **会话 FSM 安全拦截与 97.7% 省流测算**：对 48,000 Token 会话先传进行中日志（返回 `WAIT_UNSAFE_STATE` 拒绝切窗），再传完成态空闲提示符（返回 `ROLLOVER_RECOMMENDED`，单轮减负 `97.7%`，15 轮净省 `703,500` Token）。
2. **7 类密钥自动脱敏与防重复护栏**：在待封存内容中混入模拟 `sk-` Key、JWT 与 `postgres://user:pass@host` → 3 类凭据全部自动替换且落盘文件 0 明文；对同一 `source_session_id` 重复封存被 `duplicate_source_session` 精准拦截。
3. **SHA-256 保真度审计与 Windows 单行恢复**：核验必填约束与修改文件得分 `100.0%`、残余密钥 `[]`；单行恢复输出不含任何 `\n`（`windows_cmd_safe=true`）。

## 开源地址与验签状态

- 已通过 `python -m qwenpaw.plugins.check --runtime` 与 `PluginTestHost` 热重载/卸载验收
- GitHub 源码与自动化测试：[https://github.com/fatedawn/qwenpaw-plugins-2026](https://github.com/fatedawn/qwenpaw-plugins-2026)
