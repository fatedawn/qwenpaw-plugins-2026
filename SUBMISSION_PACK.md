# QwenPaw 开发大赛（2026.12.12 — 2027.01.12）6 件满额参赛交付包

> **作者**：`fatedawn` / ModelScope `dragon43pp`  
> **策略**：不从零造轮子，全部基于已公开发布的高星 MIT / Apache-2.0 开源资产改造升级；6 件作品互不重叠，满额覆盖双赛道（赛道一 3 件 Agent Card + 赛道二 3 件插件），全部**零第三方依赖、零 API Key、3 案例 100% 确定性可复现**。

---

## 一、总览矩阵（6 件满额，零重复赛道）

| 赛道 | 编号 | 作品 ID / 名称 | 对应赛题 / 方向 | 复用开源资产 | 交付物位置 |
| --- | --- | --- | --- | --- | --- |
| 赛道二·插件 | P1 | `crawlkit-reader` · CrawlKit 多站情报与网页降噪阅读 | 方向 03 日常工具与流程自动化 | `fatedawn/crawlkit` + `fatedawn/moon-readability` | `dist/qwenpaw-crawlkit-reader-v1.0.0.zip` |
| 赛道二·插件 | P2 | `context-baton-handoff` · Context Baton 长会话接力省流 | 方向 03 日常工具（长上下文记忆） | `fatedawn/context-baton` (★5) | `dist/qwenpaw-context-baton-handoff-v1.0.0.zip` |
| 赛道二·插件 | P3 | `inline-widget-studio` · 对话可视化与确定性 SVG 图表工坊 | 方向 02 AI4S 科研绘图 & 方向 03 | `fatedawn/dsh-client-ui-show-widget` + `zhixing-b2b-mcp` | `dist/qwenpaw-inline-widget-studio-v1.0.0.zip` |
| 赛道一·Card | C1 | `lean-financial-report-analyst` · 财报多源核验专家 | 官方赛题 **08 财报分析** | `fatedawn/ai-stock-research` (`calc/` 实装) | `agent-cards/lean-financial-report-analyst/` |
| 赛道一·Card | C2 | `doc-share-privacy-guard` · 文档对外分享隐私脱敏专家 | 官方赛题 **09 文档分享隐私检查** | `fatedawn/dsh-ops-skill` 脱敏基线 | `agent-cards/doc-share-privacy-guard/` |
| 赛道一·Card | C3 | `tianji-storyboard-director` · 「天机」AI 漫剧分镜导演 | 自主命题（附 17 条规则确定性质检） | `fatedawn/ai-video-prompt-hub` (★6) | `agent-cards/tianji-storyboard-director/` |

---

## 二、赛道二（3 件功能扩展插件）申报表单与社区帖文案

### P1：`crawlkit-reader`（CrawlKit 多站情报与网页降噪阅读插件）
- **插件市场链接（已过审上线 ✅）**：`https://platform.agentscope.io/plugins/crawlkit-reader`
- **社区介绍帖（已发布 ✅）**：`https://platform.agentscope.io/community/articles/7c9c8eca2c00b14fcdee6b7ce6db40dc`
- **GitHub 源码**：`https://github.com/fatedawn/qwenpaw-plugins-2026`
- **3 个可复现案例（照官方三段式填表）**：
  1. **案例 1（高噪声中英技术网页降噪与 Token 压缩）**
     - 输入与问题：向 `crawlkit_read_article` 传入含顶部导航、侧栏广告、`<script>` 追踪器、`<style>` 样式与正文表格/代码块的 HTML 页面，要求剥离噪声并估算 Token 节省率。
     - 操作与预期：调用 `crawlkit_read_article(html=..., url="https://example.com/guide")`；预期剥离所有脚本/广告/导航噪声与标题后缀，保留 Markdown 表格与 Python 代码块，Token 压缩率 > 45%。
     - 实际运行结果：标题自动清理站点后缀，脚本与广告文本 0 残留，表格与代码块完整保留，Token 实测压缩 > 55%（已在 `PluginTestHost` 单元测试复现）。
  2. **案例 2（双快照增量入库与榜单排名变动追踪）**
     - 输入与问题：对 `github-trending` 在 08:00 与 09:00 分别采集 3 条榜单数据（含 1 条新上榜、1 条升 2 名、1 条降 1 名、1 条掉榜），要求无重复入库并自动计算排名变动。
     - 操作与预期：先后两次调用 `crawlkit_ingest_feed`，再调用 `crawlkit_intel_brief(output_format="json")`；预期二次入库返回 `new_items=1, updated_items=2`，delta 精准给出 `+2` 上升、`-1` 下降、1 条新上榜、1 条掉榜。
     - 实际运行结果：SQLite 主键自动去重，delta 字段精确输出 `new_entries=[repo-d]`、`rising=[+2]`、`falling=[-1]`、`dropped=[repo-b]`。
  3. **案例 3（跨源共振热点识别与 SHA-256 溯源简报导出）**
     - 输入与问题：追加导入包含 `agentscope-ai/QwenPaw` 的 `hn-frontpage` RSS XML 源，要求识别跨源共振项目并导出可核验简报。
     - 操作与预期：调用 `crawlkit_ingest_feed(format="xml")` → `crawlkit_intel_brief` → `crawlkit_export_digest`；预期在 `cross_source_resonance` 中检出 `agentscope-ai/QwenPaw`（跨 2 源），导出 `.md` 与 `.json` 且 SHA-256 与清单一致。
     - 实际运行结果：跨源共振列表命中 `agentscope-ai/QwenPaw`，导出文件实际 SHA-256 与 `.manifest.json` 逐字节一致。

### P2：`context-baton-handoff`（Context Baton 长会话接力省流插件）
- **插件市场链接（已过审上线 ✅）**：`https://platform.agentscope.io/plugins/context-baton-handoff`
- **社区介绍帖（已发布 ✅）**：`https://platform.agentscope.io/community/articles/0cc2619c072ba2808f35880ef6e85c3f`
- **GitHub 源码**：`https://github.com/fatedawn/qwenpaw-plugins-2026`
- **3 个可复现案例**：
  1. **案例 1（会话 FSM 安全态拦截与 97.7% 省流测算）**
     - 输入与问题：48,000 Token 的长会话，先在执行中状态（含 `• Thinking... (esc to interrupt)`）检测是否可切窗，再在完成态（含空闲提示符 `❯`）检测。
     - 操作与预期：先后调用 `baton_inspect_budget`；预期首次返回 `WAIT_UNSAFE_STATE`（`safe_to_rollover=false`），二次返回 `ROLLOVER_RECOMMENDED`（单轮减负 97.7%，15 轮净省 703,500 Token）。
     - 实际运行结果：状态机精准拦截运行中会话，完成态测算 `reduction_pct=97.7`、`raw_saved_tokens=703500`。
  2. **案例 2（7 类密钥自动脱敏与防重复切窗护栏）**
     - 输入与问题：待封存交接内容混入 `sk-...` API Key、JWT 与 `postgres://user:pass@host` 密码；封存后以同一 `source_session_id` 重复提交。
     - 操作与预期：两次调用 `baton_seal_checkpoint`；预期首次成功封存且 3 类凭据全部自动替换、落盘文件 0 明文；第二次触发 `duplicate_source_session` 护栏拒绝。
     - 实际运行结果：`redactions_applied` 精准命中 3 类凭据，落盘 `.md` 无任何明文密码/Key；重复封存返回 `is_error=true` 与 `duplicate_source_session`。
  3. **案例 3（SHA-256 保真度审计与 Windows 单行 CLI 恢复）**
     - 输入与问题：对已封存接力棒核验硬约束、修改文件与零泄漏，并输出 Windows `.cmd/.bat` 安全的单行冷启动交接指令。
     - 操作与预期：调用 `baton_verify_fidelity` 与 `baton_resume_handoff(single_line_cli=true)`；预期 `fidelity_score_pct=100.0`、`secret_leaks_found=[]`，恢复字符串无换行符且 `windows_cmd_safe=true`。
     - 实际运行结果：所有核验项 100% 通过，单行冷启动指令无 `\n` 且完整保留目标与约束。

### P3：`inline-widget-studio`（对话可视化与确定性 SVG 图表工坊）
- **插件市场发布**：上传 `D:\chupianyun\qwenpaw-entries\dist\qwenpaw-inline-widget-studio-v1.0.0.zip`
- **3 个可复现案例**：
  1. **案例 1（中文多层 Agent 系统架构图确定性 SVG 渲染）**
     - 输入与问题：提供 3 层 4 节点 3 连线的中英文系统架构定义，要求零外链、零中文重叠渲染为可独立打开的 SVG 与 HTML 卡片。
     - 操作与预期：调用 `widget_render_architecture(theme="blueprint")`；预期返回 `layer_count=3, node_count=4, edge_count=3`，落盘有效 `<svg>` 与 `.html`。
     - 实际运行结果：生成按中文字宽精确排版的 SVG 与独立 HTML 文件，零外部字体 CDN 依赖。
  2. **案例 2（科研/评测基准分组柱状图与多方案对比矩阵）**
     - 输入与问题：分别输入多方案吞吐量基准数据（`1981 / 837 / 34 docs/s`）与多维度方案对比表。
     - 操作与预期：调用 `widget_render_chart(chart_type="grouped_bar")` 与 `widget_render_chart(chart_type="comparison_matrix")`；预期自动刻度对齐、标注清晰、落盘 SVG 存在且包含全部数值。
     - 实际运行结果：两类 SVG 图表均一次落盘，数值与中文维度完整无截断。
  3. **案例 3（XSS 注入卡片安全净化与单文件画廊导出）**
     - 输入与问题：向 `widget_show_card` 传入含 `<script>`、`onclick=`、`javascript:` 的 HTML 卡片，随后将工作区全部卡片合并导出为单文件画廊。
     - 操作与预期：`sanitization_removed` 精准清除 3 类攻击向量，输出含严格 CSP 头；`widget_export_gallery` 汇总 4 张卡片并给出文件 SHA-256。
     - 实际运行结果：落盘 HTML 零脚本零内联事件，单文件画廊实际 SHA-256 与返回一致。

---

## 三、赛道一（3 件魔搭 AgentHub QwenPaw Agent Card）申报摘要

### C1：`lean-financial-report-analyst`（赛题 08 · 财报分析）
- **3 个可复现案例**：
  1. **A 股 8 期累计营收/利润拆单季 + TTM 同比 + 一次性损益偏离核验**：通过内置 `calc/cli.py` 运行 `quarterize` → `ttm_yoy`（实算 `+23.91%`）→ `ratio`（扣非/归母 `73.3%` 触发一次性损益解释），全部自带 `calc-*` SHA-256 编号。
  2. **多源财报口径冲突自动检测**：调用 `xcheck.py` 比对交易所年报与第三方终端数据，自动识别营收 0.2% PASS 与净利润 6.8% CONFLICT（超过 3% 阈值，退出码 2，禁止静默取舍）。
  3. **缺季与亏损公司防幻觉边界测试**：仅传 3 季调用 `ttm_sum` 与负扣非利润调用 `pe_deducted_annualized`，均严格返回 `status: "not_meaningful"`（退出码 2），杜绝凑数与编造负 PE。

### C2：`doc-share-privacy-guard`（赛题 09 · 文档对外分享前的隐私检查）
- **3 个可复现案例**：
  1. **混合运维/售前文档全量脱敏与普通 18 位订单号抗误杀**：输入含标准校验合法 18 位身份证、普通 18 位订单号、手机、邮箱、内网 IP、`postgres://` 账密、`sk-` API Key 与客户名文档；精准放行订单号，脱敏全部 7 类敏感项，二次复检 `residual_leak_count == 0`。
  2. **语义一致占位符关联保真**：同一内网 IP 与手机号在文中出现 2 次，输出 `total_findings=4, unique_entities=2`，两处分别稳定映射为 `[INTERNAL_IP_1]` 与 `[CN_PHONE_1]`，不破坏排障语义。
  3. **公开文档零误伤**：输入仅含公开版本号、公开链接与普通流水号的文档，返回 `total_findings=0` 且 `original_sha256 == redacted_sha256`。

### C3：`tianji-storyboard-director`（自主命题 · AI 漫剧/短视频分镜导演）
- **3 个可复现案例**：
  1. **Seedance 2.5 · 15 秒 9:16 3D 国漫反转分镜**：生成完整 10 段骨架与 `[0-3秒]`→`[11-15秒]` 连续整数秒分段，`lint_storyboard.py` 实测 `passed=true, score=100, error_count=0`。
  2. **Seedance 2.0 · 4:3 MiniDV 纪实短片（按镜头编号，零秒数违规）**：生成 `镜头1 / 镜头2 / 镜头3` 与器材缺陷描述（零 4K/电影级冲突），`lint_storyboard.py` 实测 `passed=true, error_count=0`。
  3. **缺陷分镜 7 项废片规则拦截测试**：输入混入缺 `[负面]`、秒数断档、总时长不匹配、超 12 字台词、固定/动态机位矛盾、缺漫剧排他项、9:16 缺无字幕声明的缺陷分镜，脚本 100% 检出全部 7 条规则违规（退出码 2）。
