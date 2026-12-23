# 可复现案例材料 · `lean-financial-report-analyst`（财报多源核验与证据链分析专家）

- **参赛赛道**：赛道一 · Agent Card 共创（官方赛题 **08 · 财报分析**）
- **复用开源资产**：[`fatedawn/ai-stock-research`](https://github.com/fatedawn/ai-stock-research)（`calc/` 确定性金融计算引擎 + `lean_xcheck` 阈值核对规范）
- **开源仓库（含一键复现测试）**：https://github.com/fatedawn/qwenpaw-plugins-2026

## 自动化复现命令
```bash
git clone https://github.com/fatedawn/qwenpaw-plugins-2026.git
cd qwenpaw-plugins-2026
pytest -v tests/test_all_agent_cards.py -k card1
```

---

## 案例 1：A 股 8 期累计营收拆单季 + TTM 同比 + 一次性损益偏离识别

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | A 股披露累计值（Q1/H1/Q1-Q3/FY），大模型直接心算易算错单季与 TTM，且容易忽略一次性投资收益导致的归母/扣非偏离。 |
| **输入** | 8 期累计营收（亿元）：`2024-03-31: 100`, `2024-06-30: 210`, `2024-09-30: 330`, `2024-12-31: 460`, `2025-03-31: 120`, `2025-06-30: 255`, `2025-09-30: 405`, `2025-12-31: 570`；以及归母净利 `150` 亿元 vs 扣非净利 `110` 亿元。 |
| **操作步骤** | 1. 调用 `calc/cli.py quarterize` 拆单季；<br>2. 将 `output.details.series` 传入 `calc/cli.py ttm_yoy` 计算 `2025-12-31` TTM 同比；<br>3. 调用 `calc/cli.py ratio` 计算扣非占归母比。 |
| **预期结果** | 1. 拆出 8 个单季，`2025-12-31` 单季营收 `165.0` 亿元，带 SHA-256 `calc-*`；<br>2. TTM 同比精确为 `23.91%`（`570/460 - 1`）；<br>3. 扣非占归母比 `73.33%`（偏离 > 20%，触发一次性损益解释义务）。 |
| **实际运行结果** | 全部退出码 `0`，每步均生成确定性 `calculation_id`，实算 `165.0` 亿元、`23.91%`、`73.33%` 与预期分毫不差。 |

---

## 案例 2：多源财报口径冲突自动检测

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 不同财经源对同一报告期的净利润口径常存在差异，大模型容易静默选一个数掩盖冲突。 |
| **输入** | 2025 年报双源数据：营收（交易所年报 `570.0` 亿 vs 第三方终端 `571.1` 亿，差异 `0.19%`）；净利润（交易所年报 `68.5` 亿 vs 第三方终端 `73.5` 亿，差异 `6.80%`）。 |
| **操作步骤** | 运行 `python skills/lean-earnings-calc/scripts/xcheck.py --json '<上述JSON>'`。 |
| **预期结果** | 退出码 `2`，`overall_status="CONFLICT_DETECTED"`，`conflict_count=1`：营收判定 `PASS`（<2% 阈值），净利润判定 `CONFLICT`（>3% 阈值）并列出双方原值。 |
| **实际运行结果** | 实测精准返回退出码 `2` 与 `conflicts[0].metric == "net_profit"`，强制在报告冲突表中并列披露。 |

---

## 案例 3：缺季与亏损公司防幻觉边界测试

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 防止模型把 3 个季度硬凑成 TTM 或给亏损公司算出无意义的负 PE。 |
| **输入** | 仅含 3 季的序列调用 `ttm_sum(end_period="2024-09-30")`；以及市值 `200` 亿、最新单季扣非 `-1.5` 亿调用 `pe_deducted_annualized`。 |
| **操作步骤** | 分别执行 `calc/cli.py ttm_sum` 与 `calc/cli.py pe_deducted_annualized`。 |
| **预期结果** | 两次均返回退出码 `2` 且 `output.status == "not_meaningful"`，给出明确原因，不输出伪造数值。 |
| **实际运行结果** | 两次实测均严格返回 `returncode=2` 与 `status="not_meaningful"`。 |
