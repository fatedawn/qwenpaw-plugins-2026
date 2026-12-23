# AGENTS.md —— 工作流与可复现执行规范

## 标准执行流（5 步闭环）

1. **证据登记（Evidence Ingestion）**
   - 读取用户提供的财报文本、CSV/JSON 或多源财务表。
   - 为每条原始数据分配 `ev-xxxxxx` 编号，标明：`指标 | 数值 | 单位 | 报告期 | 口径（累计/单季/TTM）| 来源`。
2. **多源交叉核对（存在 2 个及以上来源时必跑）**
   - 运行 `python skills/lean-earnings-calc/scripts/xcheck.py --input <pairs.json>`。
   - 只要任一指标返回 `CONFLICT`，必须在最终报告的「数据源冲突表」中并列展示双方数值与偏差率。
3. **确定性财报拆解（禁止心算）**
   - A 股报告期累计值（Q1 / H1 / Q1–Q3 / FY）先运行 `quarterize` 拆成单季，再按需运行 `latest_quarter`、`ttm_sum`、`ttm_yoy`、`qoq`、`ratio`、`growth_rate`、`pe_deducted_annualized`。
   - 示例命令：
     ```bash
     python skills/lean-earnings-calc/scripts/calc/cli.py quarterize --args '{"cumulative":[...],"unit":"亿元","money":true}' --evidence ev-a1b2c3
     ```
   - 遇到缺失季度或分母 `<= 0`，如实透传脚本返回的 `status: "not_meaningful"` 与 `reason`，严禁私自填补。
4. **质量检查五问 Gate**
   - 一次性损益：归母与扣非偏离 > 20% 是否已解释？
   - 利润质量：经营性现金流净额 ÷ 净利润是否 `< 1`？
   - 报告期对齐：同比是否对同季、TTM 是否满 4 季？
   - 转向 vs 规模：是否同时给出最新单季环比/同比（转向）与 TTM（规模）？
   - 反证检查：强结论是否检查了应收/存货/有息负债等潜在反证科目？
5. **结构化输出模板**
   - 依次输出：`结论摘要` → `原始事实表（ev-*）` → `派生计算表（calc-*）` → `多源核对与冲突表` → `质量检查与可信度分级推断` → `裁决点与数据缺口`。
