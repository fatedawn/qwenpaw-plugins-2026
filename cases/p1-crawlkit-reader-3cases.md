# 可复现案例材料 · `crawlkit-reader`（CrawlKit 多站情报与网页降噪阅读插件）

- **参赛赛道**：赛道二 · 功能扩展插件（方向 03：日常工具连接与流程自动化）
- **插件市场链接**：https://platform.agentscope.io/plugins/crawlkit-reader
- **社区介绍帖**：https://platform.agentscope.io/community/articles/7c9c8eca2c00b14fcdee6b7ce6db40dc
- **开源仓库（含一键自动化复现测试）**：https://github.com/fatedawn/qwenpaw-plugins-2026
- **环境要求**：QwenPaw `>= 2.3.1`（SDK `1.2.0`），**零第三方 Python 依赖、零 API Key**。

## 复现方式（两种方式完全等价）
- **方式 A（QwenPaw 对话内实操）**：在插件市场安装 `crawlkit-reader` 后，按下方 3 个案例依次调用对应工具。
- **方式 B（官方 `PluginTestHost` 自动化一键复现）**：
  ```bash
  git clone https://github.com/fatedawn/qwenpaw-plugins-2026.git
  cd qwenpaw-plugins-2026
  python -m qwenpaw.plugins.check ./plugins/crawlkit-reader --runtime
  pytest -v tests/test_all_plugins.py -k crawlkit_reader
  ```

---

## 案例 1：高噪声中英文技术网页降噪提取与 Token 压缩

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 网页原文含导航栏、侧栏推广、`<script>` 追踪器、`<style>` 样式与页脚噪声，直接喂给 Agent 会浪费大量上下文 Token。 |
| **输入** | 调用 `crawlkit_read_article`，传入包含 `<nav>`、`<aside class="sidebar-promo">`、`<script>window.__TRACKER__="SHOULD_NOT_APPEAR"</script>`、`<article>`（含 `<h1>`、段落、对比表格与 Python 代码块）及 `<footer>` 的 HTML 字符串，以及 `url="https://example.com/guide"`。 |
| **操作步骤** | 1. 在 QwenPaw 中调用 `crawlkit_read_article(html=<上述HTML>, url="https://example.com/guide")`。<br>2. 检查返回标题、正文 Markdown 与顶部 Token 压缩统计行。 |
| **预期结果** | 1. 标题自动剔除 `- 某技术博客` 后缀，保留 `QwenPaw SDK 1.2 实战指南`；<br>2. `SHOULD_NOT_APPEAR` 与 `限时特惠推广广告` 均彻底消失；<br>3. Markdown 表格（含 `1981 docs/s`）与 ```` ```python ```` 代码块完整保留；<br>4. 输出明确 Token 压缩率（`> 45%`）。 |
| **实际运行结果** | 通过 `PluginTestHost` 实测：`is_error=False`，标题清理干净，脚本/广告 0 残留，表格与代码块 100% 完整保留，Token 实测压缩率达 `55%+`（原始 HTML 字节降至纯净正文）。 |

---

## 案例 2：双快照增量采集与榜单排名变动（New / Rising / Falling / Dropped）追踪

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 热榜或开源趋势反复抓容易在数据库产生重复记录，且很难直接看清哪些项目新上榜、上升、下降或掉榜。 |
| **输入** | 同一源 `github-trending` 的两份快照：<br>- 快照 1（`2026-12-23T08:00:00Z`）：`#1 repo-a (agentscope-ai/QwenPaw)`, `#2 repo-b (fatedawn/crawlkit)`, `#3 repo-c (fatedawn/context-baton)`。<br>- 快照 2（`2026-12-23T09:00:00Z`）：`#1 repo-c`（升 2 名）, `#2 repo-a`（降 1 名）, `#3 repo-d (fatedawn/moon-readability)`（新上榜）；`repo-b` 掉榜。 |
| **操作步骤** | 1. 调用 `crawlkit_ingest_feed(source="github-trending", items=<快照1>, captured_at="2026-12-23T08:00:00Z")`；<br>2. 调用 `crawlkit_ingest_feed(source="github-trending", items=<快照2>, captured_at="2026-12-23T09:00:00Z")`；<br>3. 调用 `crawlkit_intel_brief(output_format="json")`。 |
| **预期结果** | 1. 首次入库 `new_items=3, updated_items=0`；二次入库 `new_items=1, updated_items=2`（主键自动去重）；<br>2. `deltas["github-trending"]` 准确返回：`new_entries=[repo-d]`、`rising=[repo-c, +2]`、`falling=[repo-a, -1]`、`dropped=[repo-b]`。 |
| **实际运行结果** | 实测返回值与预期 100% 逐字段吻合，工作区 SQLite `crawlkit_intel.sqlite` 增量去重正常，`seen_count` 正确递增至 `2`。 |

---

## 案例 3：跨源共振热点识别与 SHA-256 溯源简报导出

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 多平台情报源并行采集后，自动发现跨社区同时引爆的共振项目，并生成防篡改的可审计交付简报。 |
| **输入** | 承接案例 2，再导入一份 RSS 2.0 XML 格式的 `hn-frontpage` 源，包含标题 `Show HN: agentscope-ai/QwenPaw Plugin SDK v2.3.1` 与链接 `https://github.com/agentscope-ai/QwenPaw`。 |
| **操作步骤** | 1. 调用 `crawlkit_ingest_feed(source="hn-frontpage", raw_payload=<RSS XML>, format="xml")`；<br>2. 调用 `crawlkit_intel_brief(output_format="json")` 查看 `cross_source_resonance`；<br>3. 调用 `crawlkit_export_digest(digest_name="test-run")`，核验导出 `.md` 文件的 SHA-256。 |
| **预期结果** | 1. RSS 解析 `total_ingested=1`；<br>2. `cross_source_resonance` 自动检出 `agentscope-ai/QwenPaw` 在 `github-trending` 与 `hn-frontpage` 2 个源共振；<br>3. 导出 `.md` / `.json` / `.manifest.json`，文件实际 SHA-256 与清单值完全一致。 |
| **实际运行结果** | 实测 `cross_source_resonance` 命中 `agentscope-ai/QwenPaw`，导出文件路径存在且 `hashlib.sha256(md_path.read_bytes()).hexdigest() == exp["markdown_sha256"]` 校验通过，随后 `reload()` 与 `unload()` 均 `clean & quiescent`。 |
