# 可复现案例材料 · `inline-widget-studio`（对话可视化与确定性 SVG 图表工坊）

- **参赛赛道**：赛道二 · 功能扩展插件（方向 02 AI for Science 科研绘图 & 方向 03 日常工具）
- **插件市场链接**：https://platform.agentscope.io/plugins/inline-widget-studio
- **开源仓库（含一键自动化复现测试）**：https://github.com/fatedawn/qwenpaw-plugins-2026
- **环境要求**：QwenPaw `>= 2.3.1`（SDK `1.2.0`），**零第三方 Python 依赖、零外链 CDN、零 API Key**。

## 复现方式
```bash
git clone https://github.com/fatedawn/qwenpaw-plugins-2026.git
cd qwenpaw-plugins-2026
python -m qwenpaw.plugins.check ./plugins/inline-widget-studio --runtime
pytest -v tests/test_all_plugins.py -k inline_widget_studio
```

---

## 案例 1：中文多层 Agent 系统架构图确定性 SVG 渲染

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 大模型手写 SVG 经常算错中文字宽导致文字溢出重叠，或依赖外部字体/JS CDN 导致离线打不开。 |
| **输入** | 调用 `widget_render_architecture`，传入 `title="QwenPaw 多智能体插件架构"`, `theme="blueprint"`，3 层（接入层 / 编排层 / 存储层）共 4 个中英文节点与 3 条带标签连线。 |
| **操作步骤** | 调用 `widget_render_architecture` 并读取返回的 `svg_path` 与 `html_path`。 |
| **预期结果** | 返回 `layer_count=3, node_count=4, edge_count=3`；落盘 `.svg` 以 `<svg ` 开头、包含全部中文标题与节点标签且无外链 CDN。 |
| **实际运行结果** | `PluginTestHost` 实测精准落盘 `.svg` 与独立 `.html`，字宽自适应无重叠，带 SHA-256 指纹。 |

---

## 案例 2：科研基准分组柱状图与多方案对比矩阵 SVG

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 科研实验数据对比与技术选型矩阵用纯文本展示不够直观。 |
| **输入** | 1. 分组柱状图：`labels=["Native", "JS", "Mozilla+jsdom"]`, `values=[1981, 837, 34]`, `unit=" docs/s"`；<br>2. 对比矩阵：`labels=["外部依赖", "Token 节省", "密钥脱敏"]`，2 套方案共 6 项指标，`theme="dark"`。 |
| **操作步骤** | 分别调用 `widget_render_chart(chart_type="grouped_bar")` 与 `widget_render_chart(chart_type="comparison_matrix")`。 |
| **预期结果** | 自动计算纵轴刻度、柱高与表格网格，输出有效 `.svg` 文件并完整标注 `1981 docs/s` 等全部指标。 |
| **实际运行结果** | 两张 SVG 图表均一次生成落盘，数值与中文标签完整无截断。 |

---

## 案例 3：XSS 注入 HTML 卡片安全净化与单文件画廊导出

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 渲染任意 HTML 卡片时存在 `<script>`、内联 `onclick=` 与 `javascript:` XSS 注入风险，同时需要把多张图表一键汇总为可分享报告。 |
| **输入** | 向 `widget_show_card` 传入 `'<div onclick="steal()"><h3>安全汇总</h3><a href="javascript:alert(1)">link</a><script>alert(1)</script></div>'`；随后调用 `widget_export_gallery`。 |
| **操作步骤** | 1. 调用 `widget_show_card` 检查返回的 `sanitization_removed` 与落盘 HTML；<br>2. 调用 `widget_export_gallery(title="QwenPaw 评测可视化总报告")` 并核验 SHA-256。 |
| **预期结果** | 1. `sanitization_removed` 精确记录 `script_tags=1, inline_event_handlers=1, javascript_uris=1`，落盘 HTML 不含 `<script>`/`onclick=` 且含严格 `Content-Security-Policy`；<br>2. 画廊合并全部 4 张卡片为单文件 HTML，文件字节 SHA-256 与返回一致。 |
| **实际运行结果** | 实测全部安全断言与哈希校验 100% 通过，`reload()` 与 `unload()` 均 `clean & quiescent`。 |
