# 【插件分享】CrawlKit Reader & Intel Digest：零依赖、零 API Key 的多站情报增量采集与网页降噪阅读插件

在日常用 QwenPaw 读长技术文章、追 GitHub Trending / Hacker News / 技术社区动态时，最常遇到两个痛点：
1. **原始网页噪声太多**：导航栏、侧边栏广告、脚本和推荐流把上下文撑爆，白白烧掉一大半 Token；
2. **榜单与 RSS 每次全量重抓**：很难一眼看出今天相比昨天有哪些项目**新上榜、飙升、掉榜**，更难发现同一个开源项目在多个社区同时引爆的**跨源共振**。

基于我已开源的两个 MIT 项目 [`fatedawn/crawlkit`](https://github.com/fatedawn/crawlkit) 与 [`fatedawn/moon-readability`](https://github.com/fatedawn/moon-readability)，我为 **QwenPaw 2.3.1+（公共 SDK 1.2）** 封装了零第三方依赖、零 API Key 的 `crawlkit-reader` 插件。

## 核心功能（4 个原生工具 + `/intel` 快捷命令）

- **`crawlkit_read_article`**：中英日韩友好的 DOM 启发式网页降噪器，自动剥离脚本/样式/导航/侧栏/广告、清理标题站点后缀、完整保留表格与代码块，并输出精确的 LLM Token 压缩率（典型节省 **45%–85%**）。
- **`crawlkit_ingest_feed`**：支持直接导入结构化列表、RSS/Atom XML、Discourse/GitHub JSON 或实时 URL，增量落入工作区隔离 SQLite，主键自动去重、自动提取 `github_repo` / `domain` / `version_tag` 实体并保留历史榜单快照。
- **`crawlkit_intel_brief`**：一键生成多源每日情报简报，自动对比最近两次快照的**新上榜 / 上升 / 下降 / 掉榜**变动，自动识别**跨源共振热点**，支持关键词检索。
- **`crawlkit_export_digest`**：导出 Markdown + JSON 简报与 **SHA-256 溯源清单**到工作区存储。
- **`/intel [关键词]`**：对话内快捷巡检最新情报简报。

## 3 个可复现验收案例（均已内置在 `PluginTestHost` 单元测试中）

1. **高噪声技术网页降噪与 Token 压缩**：传入含导航、侧栏广告、`<script>` 与表格/代码块的 HTML → 0 脚本/广告残留，表格与 Python 代码块完整保留，Token 实测压缩 > 55%。
2. **双快照增量入库与排名变动追踪**：对 `github-trending` 先后两次入库（含新上榜、升 2 名、降 1 名、掉榜）→ SQLite 主键去重无冗余，`deltas` 精准输出 `+1 new, 1 rising (+2), 1 falling (-1), 1 dropped`。
3. **跨源共振与 SHA-256 溯源导出**：追加导入提及同一仓库的 `hn-frontpage` RSS XML → 自动识别跨 2 源共振项目，导出 `.md` 与 `.json` 字节哈希与 `.manifest.json` 逐字节一致。

## 开源地址与验签状态

- 插件已通过官方 `python -m qwenpaw.plugins.check --runtime` 与 `PluginTestHost` 热重载/干净卸载验收
- GitHub 源码与完整测试套件：[https://github.com/fatedawn/qwenpaw-plugins-2026](https://github.com/fatedawn/qwenpaw-plugins-2026)
