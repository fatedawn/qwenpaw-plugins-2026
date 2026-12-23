# 可复现案例材料 · `context-baton-handoff`（Context Baton 长会话接力省流插件）

- **参赛赛道**：赛道二 · 功能扩展插件（方向 03：日常工具连接与流程自动化 / 长上下文记忆）
- **插件市场链接**：https://platform.agentscope.io/plugins/context-baton-handoff
- **社区介绍帖**：https://platform.agentscope.io/community/articles/0cc2619c072ba2808f35880ef6e85c3f
- **开源仓库（含一键自动化复现测试）**：https://github.com/fatedawn/qwenpaw-plugins-2026
- **环境要求**：QwenPaw `>= 2.3.1`（SDK `1.2.0`），**零第三方 Python 依赖、零 API Key**。

## 复现方式
```bash
git clone https://github.com/fatedawn/qwenpaw-plugins-2026.git
cd qwenpaw-plugins-2026
python -m qwenpaw.plugins.check ./plugins/context-baton-handoff --runtime
pytest -v tests/test_all_plugins.py -k context_baton
```

---

## 案例 1：会话 FSM 安全切窗拦截与 97.7% Token 省流测算

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 在长会话上下文膨胀至 48,000 Token 时，防止在 Agent 仍在输出/思考中途误切窗，并在安全空闲态准确量化切窗收益。 |
| **输入** | - 输入 A（进行中）：`transcript="Running tests...\n• Thinking... (12s • esc to interrupt)"`, `current_context_tokens=48000, turns_remaining=15`。<br>- 输入 B（空闲完成态）：`transcript="All 106 tests passed.\n────────────────────\n❯ \n────────────────────"`, `current_context_tokens=48000, target_handoff_tokens=1100, turns_remaining=15`。 |
| **操作步骤** | 依次调用 `baton_inspect_budget` 传入输入 A 与输入 B。 |
| **预期结果** | - 输入 A 返回 `recommendation="WAIT_UNSAFE_STATE"`, `session_fsm.state="PROCESSING"`, `safe_to_rollover=false`；<br>- 输入 B 返回 `recommendation="ROLLOVER_RECOMMENDED"`, `reduction_pct=97.7`, `raw_saved_tokens=703500`。 |
| **实际运行结果** | `PluginTestHost` 实测结果与预期完全一致，精准拦截进行中会话并算出未来 15 轮净省 `703,500` Token（单轮压缩 `97.7%`）。 |

---

## 案例 2：7 类敏感凭据自动脱敏与防重复切窗护栏

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 交接长会话时最怕把对话里出现过的 API Key、JWT、数据库连接串密码带进新窗口或持久化文件，也怕脚本重复触发多次切窗。 |
| **输入** | 调用 `baton_seal_checkpoint`，设置 `source_session_id="sess-alpha-01"`，在 `open_risks` 中故意混入模拟 `sk-demo1234567890abcdef`、标准三段式 JWT 以及 `postgres://admin:supersecret99@db.internal:5432/app`；封存后再以同一 `source_session_id` 二次调用。 |
| **操作步骤** | 1. 首次调用 `baton_seal_checkpoint` 并读取落盘的 `handoffs/<baton_id>.md`；<br>2. 不传 `force_retry=true` 以相同 `source_session_id="sess-alpha-01"` 再次调用。 |
| **预期结果** | 1. 首次返回 `sealed=true`，`redactions_applied` 精准记录 `provider_api_key=1, jwt_token=1, url_credentials=1`，落盘 Markdown 文件不含任何明文 Key/JWT/密码；<br>2. 第二次调用返回 `is_error=true`，触发 `duplicate_source_session` 护栏拒绝重复切窗。 |
| **实际运行结果** | 首次成功生成带 SHA-256 的脱敏交接包，落盘 `.md` 经断言 0 明文残留；二次重复封存被精准拦截。 |

---

## 案例 3：SHA-256 保真度体检与 Windows 安全单行冷启动恢复

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 切入新窗口前核验交接包未被篡改、核心硬约束和已改文件未丢失，并兼容 Windows `.cmd/.bat` 多行参数截断坑。 |
| **输入** | 案例 2 生成的 `baton_id`，`required_constraints=["Zero third-party dependencies", "Never commit secrets"]`，`required_files=["plugins/context-baton-handoff/main.py"]`。 |
| **操作步骤** | 1. 调用 `baton_verify_fidelity`；<br>2. 调用 `baton_resume_handoff(baton_id=..., single_line_cli=true)`。 |
| **预期结果** | 1. 返回 `passed=true, fidelity_score_pct=100.0, sha256_integrity_valid=true, secret_leaks_found=[]`；<br>2. 恢复输出 `windows_cmd_safe=true`，文本不含任何 `\n` 换行符且完整保留任务目标。 |
| **实际运行结果** | 实测 `fidelity_score_pct=100.0`、零泄漏，单行冷启动文本无换行符，插件 `reload()` 与 `unload()` 均 `clean & quiescent`。 |
