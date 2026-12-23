---
name: lean-earnings-calc
description: 财报拆解与多源核验确定性计算技能（复用自 fatedawn/ai-stock-research）：报告期累计值拆单季（quarterize）、TTM / TTM 同比 / 环比、比率（ratio）、扣非×4 年化 PE 及多源阈值冲突检测（xcheck.py）。零心算，每笔输出带 SHA-256 calculation_id。
---

# `lean-earnings-calc` 技能手册

本技能直接打包自开源项目 `fatedawn/ai-stock-research` 的 `calc/` 引擎与 `earnings-analysis` 口径规范，所有财务算术必须经由本目录脚本执行，严禁模型心算。

## 可用确定性脚本

1. **财报计算引擎**：`python {baseDir}/scripts/calc/cli.py <function> --args '<JSON>' [--evidence ev-xxxxxx]`
   - 查看全部 24 个函数：`python {baseDir}/scripts/calc/cli.py list`
   - 核心函数：
     - `quarterize`：A 股累计值拆单季（`period` 严格使用季末日 `YYYY-MM-DD`，即 `03-31 / 06-30 / 09-30 / 12-31`，拆分序列在 `output.details.series`）
     - `latest_quarter`：提取最新非空单季
     - `ttm_sum`：近 4 季滚动汇总（任一季缺失严格返回 `not_meaningful`）
     - `ttm_yoy`：TTM 同比（需连续 8 季）
     - `qoq`：最新单季环比（仅作拐点信号，禁止当年化增速）
     - `ratio`：毛利率 / 净利率 / 费用率 / 经营现金流÷净利润（分母 ≤ 0 返回 `not_meaningful`）
     - `growth_rate`：同期同比增速
     - `pe_deducted_annualized`：扣非×4 年化 PE（负利润返回 `not_meaningful`）
   - 退出码规范：`0 = ok`，`2 = not_meaningful`，`3 = error`。
2. **多源冲突核对器**：`python {baseDir}/scripts/xcheck.py --json '[...]'`（或 `--input file.json`）
   - 默认冲突阈值：股价 `1%`、营收 `2%`、总市值/净利润/扣非/EPS/经营现金流 `3%`、PE `8%`；正负号反转直接标 `CONFLICT`。
   - 退出码：`0 = ALL_PASS`，`2 = CONFLICT_DETECTED`。

## 四条硬纪律

1. 累计值先经 `quarterize` 拆单季，再算 TTM 与环比。
2. 扣非与归母并列报；两者偏离 > 20% 必查一次性损益。
3. 所有事实数字引用 `ev-*`，所有派生数字照抄脚本的 `display` 与 `calculation_id`（`calc-*`）。
4. 缺失季度与负利润场景如实展示 `not_meaningful`，绝不补数或编造。
