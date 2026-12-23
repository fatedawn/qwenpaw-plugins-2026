# Inline Widget Studio · Deterministic SVG & Visual Cards (`inline-widget-studio`)

> 零依赖、零外链 CDN、零中文乱码的 QwenPaw SDK 1.2 对话可视化与科研/汇报出图插件。  
> 移植自开源项目 [`fatedawn/dsh-client-ui-show-widget`](https://github.com/fatedawn/dsh-client-ui-show-widget)（MIT）与 [`fatedawn/zhixing-b2b-mcp`](https://github.com/fatedawn/zhixing-b2b-mcp) 确定性架构图引擎。

## 核心能力（4 个原生工具 + `/widgets` 命令 + 视觉优先系统提示词）

| 工具 / 扩展 | 能力说明 |
| --- | --- |
| `widget_render_architecture` | 按中文字宽自动测算节点尺寸与分层布局，确定性输出零重叠、零乱码的 **分层系统架构图 / 流程图 SVG** 与独立 HTML 预览卡（支持 `editorial` / `dark` / `blueprint` 三套主题） |
| `widget_render_chart` | 确定性生成论文/汇报级 **柱状图 (`bar`)、分组柱状图 (`grouped_bar`)、折线图 (`line`)、多方案对比矩阵 (`comparison_matrix`)** SVG 与 HTML |
| `widget_show_card` | 对话内联 HTML/SVG 小组件安全封装器：自动剔除 `<script>`、`<iframe>`、内联 `on*=` 事件处理器与 `javascript:` 协议，输出带 CSP 防护的离线单文件 HTML 卡片并返回净化审计报告 |
| `widget_export_gallery` | 将工作区内的多张架构图、数据图与卡片一键汇总为单文件离线 **可视化报告画廊 HTML** + SHA-256 校验值 |
| `/widgets` & `PromptSpec` | 系统提示词驱动模型遇到结构/对比/流程优先出图；`/widgets` 一键查看全部已渲染组件 |

## 环境要求

- **QwenPaw 版本**：`>= 2.3.1`（SDK `1.2.0`）
- **外部依赖 / API Key**：**零第三方依赖、零外链 CDN、零 API Key**

## 3 个可复现验收案例

### 案例 1：中文多层 Agent 系统架构图确定性 SVG 渲染
- **输入**：向 `widget_render_architecture` 传入 3 层共 5 个中英文节点（接入层 / 编排层 / 存储层）与 4 条带标签连线（`theme="blueprint"`）。
- **预期**：输出有效 `<svg>` 与 `.html` 落盘路径，`layer_count=3, node_count=5, edge_count=4`，所有中文标签按视觉宽度自动撑开不截断、不依赖任何外部字体 CDN。

### 案例 2：科研/评测基准分组柱状图与多方案对比矩阵渲染
- **输入**：向 `widget_render_chart` 分别传入 `grouped_bar`（多模型吞吐量对比，单位 `docs/s`）与 `comparison_matrix`（3 方案 4 维度矩阵）。
- **预期**：自动计算坐标刻度与数值标注，生成零重叠 SVG，文件落盘且可独立离线打开。

### 案例 3：含 XSS 注入片段的 HTML 卡片安全净化 + 单文件画廊导出
- **输入**：向 `widget_show_card` 传入混有 `<script>alert(1)</script>`、`onclick="steal()"` 与 `href="javascript:void(0)"` 的 HTML 卡片，再调用 `widget_export_gallery`。
- **预期**：`sanitization_removed` 精准记录 3 类危险向量均被剔除，落盘 HTML 含严格 `Content-Security-Policy` 且不含任何 `<script>`；`widget_export_gallery` 将 3 张卡片合并为单文件报告并输出 SHA-256。
