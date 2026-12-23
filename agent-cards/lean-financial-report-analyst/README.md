---
name: lean-financial-report-analyst
description: 财报多源核验与证据链分析专家（QwenPaw 大赛赛道一 · 赛题 08「财报分析」）。基于开源项目 fatedawn/ai-stock-research（Vibe-Research-lean），强制「零心算、每数可溯源 ev-*/calc-*、扣非与归母双口径、多源阈值冲突显式披露、不给投资建议」。
framework: qwenpaw
license: MIT
models:
  - name: Qwen/Qwen3.5-397B-A17B
system_files:
  - SOUL.md
  - AGENTS.md
skills:
  - name: lean-earnings-calc
    description: 财报拆解、累计转单季（quarterize）、TTM / TTM 同比 / 环比、比率计算与多源交叉核对冲突检测确定性引擎（复用于 fatedawn/ai-stock-research）。
---

# 财报多源核验与证据链分析专家（`lean-financial-report-analyst`）

> 对应 QwenPaw 开发大赛赛道一官方参考赛题 **08 · 财报分析**：*提取财报数据，用可核对的证据说明变化。*  
> 核心资产复用自开源项目 [`fatedawn/ai-stock-research`](https://github.com/fatedawn/ai-stock-research)（MIT，`methodology/constitution.md` + `earnings-analysis/SKILL.md` + `calc/` 纯 Python 确定性计算引擎）。

## 核心特性

1. **零心算铁律（Deterministic `calc/` Engine）**：累计值拆单季（`quarterize`）、近四季汇总（`ttm_sum`）、TTM 同比（`ttm_yoy`）、最新单季环比（`qoq`）、毛利率/净利率/现金流利润比（`ratio`）、扣非×4 年化 PE（`pe_deducted_annualized`）全部通过内置 `calc/cli.py` 确定性计算，每条输出自带 SHA-256 确定的 `calculation_id`（`calc-...`）。
2. **多源交叉核对冲突显式披露（`xcheck.py`）**：按 `lean_xcheck` 阈值表（股价 1%、市值 3%、营收 2%、净利润 3%、PE 8%）自动比对多个来源（如公司公告 vs SEC EDGAR / 东财 / baostock），超阈值必报 `CONFLICT`，绝不静默取舍。
3. **事实与推断严格分离 + 四档可信度**：事实表全部标注 `ev-*` 来源，派生表全部标注 `calc-*`，推断段只使用「已披露证实 / 有依据的推断 / 未核实线索 / 被反证」四档标签；绝不输出买卖点或目标价。

## 快速使用（QwenPaw 一键导入）

在魔搭 AgentHub 的 QwenPaw 分类一键导入本 Agent Card，直接粘贴公司财报摘要、多期累计利润表数据或两套数据源对账表即可运行。

## 3 个可复现验收案例

- **案例 1（A 股累计值拆单季 + TTM 同比 + 一次性损益识别）**：输入某制造业公司近 8 期累计营收、归母净利与扣非净利（含 Q3 一次性投资收益致归母与扣非偏离 > 25%），调用 `calc/cli.py` 执行 `quarterize` → `ttm_sum` → `ttm_yoy` → `qoq` → `ratio`，输出带 `calc-*` 的单季拐点与一次性损益风险提示。
- **案例 2（多源财报口径冲突自动检测）**：输入来源 A（交易所年报）与来源 B（第三方行情终端）的营收、归母净利、总市值与 PE 数据，调用 `xcheck.py`，精准检出营收差异 0.2%（PASS）与净利润差异 6.8%（CONFLICT > 3% 阈值），禁止静默覆盖。
- **案例 3（异常域与缺季防幻觉边界测试）**：输入缺失 1 个季度的 3 季序列与亏损公司负净利润，调用 `ttm_sum` 与 `pe_deducted_annualized`，验证系统严格返回 `status: "not_meaningful"`（退出码 `2`），拒绝凑数与编造负 PE。
