# 【QwenPaw Agent Card】财报多源核验与证据链分析专家：零心算、ev-*/calc-* 全溯源、多源冲突显式披露

对应 QwenPaw 开发大赛赛道一官方赛题 **08 · 财报分析**（*提取财报数据，用可核对的证据说明变化*）。

本 Agent Card 直接复用开源项目 [`fatedawn/ai-stock-research`](https://github.com/fatedawn/ai-stock-research)（Vibe-Research-lean，MIT）的金融研究宪法、`earnings-analysis` 技能口径地图以及纯 Python 确定性计算引擎 `calc/`，彻底根治大模型分析财报时最常见的四大顽疾：心算出错、累计值与单季混算、静默掩盖数据源口径冲突、对缺季或亏损公司强行编造估值倍数。

## 核心能力与执行铁律

1. **零心算确定性引擎（`calc/cli.py`）**：内嵌 24 个纯 Python 财务函数（`quarterize` 累计拆单季、`ttm_sum`、`ttm_yoy`、`qoq`、`ratio`、`pe_deducted_annualized` 等），每次计算基于输入与版本生成确定性 SHA-256 `calculation_id`（`calc-...`）。
2. **多源阈值冲突显式披露（`xcheck.py`）**：自动按股价 1%、营收 2%、市值/净利润/扣非/EPS/现金流 3%、PE 8% 阈值核对多方来源，超阈值强制输出 `CONFLICT` 冲突表，严禁静默选边。
3. **事实与推断严格分离 + 四档可信度**：事实表标 `ev-*`，派生表标 `calc-*`，推断段只用「已披露证实 / 有依据的推断 / 未核实线索 / 被反证」；绝不给买卖建议或目标价。

## 3 个可复现验收案例

1. **A 股 8 期累计营收拆单季 + TTM 同比 + 一次性损益偏离识别**：通过 `calc/cli.py` 运行 `quarterize` → `ttm_yoy`（实算 `+23.91%`）→ `ratio`（扣非占归母 `73.3%` 触发一次性损益解释），全程附 `calc-*` 编号。
2. **多源财报口径冲突自动检测**：调用 `xcheck.py` 比对交易所年报与第三方终端数据，自动判定营收差异 0.2%（PASS）与净利润差异 6.8%（CONFLICT > 3% 阈值，退出码 2）。
3. **缺季与亏损公司防幻觉边界测试**：仅传 3 季调用 `ttm_sum`、传负扣非利润调用 `pe_deducted_annualized`，均严格返回 `status: "not_meaningful"`（退出码 2），拒绝凑数与编造负 PE。

- 魔搭 AgentHub 一键导入链接：[https://www.modelscope.cn/agents/dragon43pp/lean-financial-report-analyst](https://www.modelscope.cn/agents/dragon43pp/lean-financial-report-analyst)
- GitHub 源码与自动化测试：[https://github.com/fatedawn/qwenpaw-plugins-2026](https://github.com/fatedawn/qwenpaw-plugins-2026)
