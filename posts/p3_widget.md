# 【插件分享】Inline Widget Studio · 对话可视化与确定性 SVG 图表工坊（零外链、零中文乱码、XSS 安全净化）

大模型默认习惯用大段散文、ASCII 字符画或超宽 Markdown 表格解释系统架构、实验数据与方案对比；而直接让模型手写 SVG 又经常出现中文字宽估算失误导致文字截断重叠，或者输出不安全的内联脚本。

我把开源项目 [`fatedawn/dsh-client-ui-show-widget`](https://github.com/fatedawn/dsh-client-ui-show-widget) 的「结构化回答优先出图」理念与 [`fatedawn/zhixing-b2b-mcp`](https://github.com/fatedawn/zhixing-b2b-mcp) 的确定性中文图表排版思想结合，为 **QwenPaw SDK 1.2** 打造了零第三方依赖、零外链 CDN、零 API Key 的 `inline-widget-studio` 插件。

## 核心功能（4 个原生工具 + `/widgets` 命令 + 视觉优先系统 Prompt）

- **`widget_render_architecture`**：按中英文视觉字宽精确测算节点与分层坐标，确定性输出零重叠、零中文乱码的分层系统架构图 / 流程图 SVG 与独立离线 HTML 卡片（支持 `editorial` / `dark` / `blueprint` 三套主题）。
- **`widget_render_chart`**：为科研实验对比（AI for Science）与业务汇报确定性渲染**柱状图 (`bar`)、分组柱状图 (`grouped_bar`)、折线图 (`line`)、多方案对比矩阵 (`comparison_matrix`)** SVG，自动刻度与数值标注。
- **`widget_show_card`**：对话内联 HTML/SVG 卡片安全封装器，自动剥离 `<script>`、`<iframe>`、内联 `on*=` 事件与 `javascript:` 协议，注入严格 `Content-Security-Policy`，并返回净化审计清单。
- **`widget_export_gallery`**：将工作区内的多张架构图、数据图与卡片一键汇总为单文件离线 HTML 报告画廊，附 SHA-256 校验值。

## 3 个可复现验收案例

1. **中文多层 Agent 系统架构图渲染**：输入 3 层 4 节点 3 连线中英文架构定义（`theme="blueprint"`）→ 精准输出 `layer_count=3, node_count=4, edge_count=3` 零重叠 SVG 与离线 HTML，零外链 CDN。
2. **科研评测分组柱状图与多方案对比矩阵**：分别输入吞吐量基准数据（`1981 / 837 / 34 docs/s`）与 3 维度对比矩阵 → 自动缩放坐标轴并清晰标注全部中英文数值。
3. **XSS 卡片安全净化与单文件画廊导出**：传入混有 `<script>`、`onclick=`、`javascript:` 的卡片 → 精准清除 3 类攻击向量并输出严格 CSP HTML；画廊导出合并全部 4 张卡片并输出一致的 SHA-256。

## 开源地址与验签状态

- 已通过 `python -m qwenpaw.plugins.check --runtime` 与 `PluginTestHost` 热重载/卸载验收
- GitHub 源码与完整测试：[https://github.com/fatedawn/qwenpaw-plugins-2026](https://github.com/fatedawn/qwenpaw-plugins-2026)
