# CrawlKit Reader & Multi-Source Intelligence Digest (`crawlkit-reader`)

> 零依赖、零 API Key 的 QwenPaw SDK 1.2 多站情报采集与极速网页降噪阅读插件。  
> 基于开源项目 [`fatedawn/crawlkit`](https://github.com/fatedawn/crawlkit)（MIT）与 [`fatedawn/moon-readability`](https://github.com/fatedawn/moon-readability)（MIT）改造。

## 核心能力（4 个原生工具 + `/intel` 快捷命令）

| 工具 / 命令 | 能力说明 | 适用场景 |
| --- | --- | --- |
| `crawlkit_read_article` | 中英日韩友好 HTML→Markdown 降噪正文提取，剥离导航/脚本/广告/侧栏并计算 LLM Token 压缩率（典型节省 **45%–85%**） | 阅读长技术文章、博客、文档网页，避免爆上下文 |
| `crawlkit_ingest_feed` | 支持结构化列表、RSS/Atom XML、Discourse/GitHub JSON 或实时 URL 增量落入工作区 SQLite，自动去重、提取 GitHub 仓库/域名/版本实体并记录榜单快照 | 定时监控热榜、开源趋势、技术社区动态 |
| `crawlkit_intel_brief` | 生成结构化每日情报简报：自动对比最近两次快照的**新上榜 / 上升 / 下降 / 掉榜**变动，识别**跨源共振热点**，支持关键词检索 | 每日晨报、热点异动追踪、关键词情报检索 |
| `crawlkit_export_digest` | 将简报导出为 Markdown + JSON + **SHA-256 溯源清单**并持久化至工作区存储 | 团队周报存档、可审计情报交付 |
| `/intel [关键词]` | 快捷斜杠命令，一键查看当前工作区最新情报简报 | 对话内快速巡检 |

## 环境要求与安装

- **QwenPaw 版本**：`>= 2.3.1`（SDK `1.2.0`）
- **Python 依赖**：**零第三方依赖**（纯 Python 标准库 `sqlite3` / `html.parser` / `xml.etree.ElementTree` / `urllib.request`）
- **API Key 要求**：**无需任何 API Key**

## 3 个可复现验收案例

### 案例 1：高噪声中文/英文技术网页降噪提取与 Token 压缩
- **输入**：向 `crawlkit_read_article` 传入包含顶部导航栏、侧边栏广告、推荐列表、`<script>`/`<style>` 脚本与正文代码块/表格的 HTML。
- **预期**：剥离所有导航、广告与脚本噪声，清理标题站点后缀，保留正文标题、列表、表格与代码块，并输出准确的 Token 压缩比（`> 45%`）。
- **实际验证**：`raw_tokens_est` 降至 `clean_tokens_est`（典型压缩 `60%+`），所有 `<script>`/侧栏广告文本均不存在于输出 Markdown 中，表格与代码块 100% 完整保留。

### 案例 2：双快照增量采集与榜单排名变动（New / Rising / Falling / Dropped）追踪
- **输入**：对同一源 `github-trending` 依次调用两次 `crawlkit_ingest_feed`（第 1 次含 3 个项目，第 2 次其中 1 个上升 2 名、1 个下降 1 名、1 个掉榜、1 个新上榜），随后调用 `crawlkit_intel_brief`。
- **预期**：SQLite 中不产生重复主键（老项目 `seen_count = 2`），简报准确输出 `+1 new, 1 rising (+2), 1 falling (-1), 1 dropped`，并自动提取正文中的 `github_repo` 与 `version_tag` 实体。
- **实际验证**：通过 `PluginTestHost` 自动化测试 100% 确定性复现。

### 案例 3：跨源共振热点识别与 SHA-256 溯源简报导出
- **输入**：向 `crawlkit_ingest_feed` 分别导入 `github-trending` 与 `hn-frontpage` 两个来源（共同提及 `agentscope-ai/QwenPaw`），调用 `crawlkit_intel_brief` 后再调用 `crawlkit_export_digest`。
- **预期**：`cross_source_resonance` 自动识别 `agentscope-ai/QwenPaw` 出现在 2 个独立源中；`crawlkit_export_digest` 生成 `.md`、`.json` 与 `.manifest.json`，文件字节的 SHA-256 与清单完全一致。
- **实际验证**：通过 `PluginTestHost` 自动化测试与 `python -m qwenpaw.plugins.check --runtime` 双重验证。
