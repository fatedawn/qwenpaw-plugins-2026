# 可复现案例材料 · `doc-share-privacy-guard`（文档对外分享前隐私检查与脱敏专家）

- **参赛赛道**：赛道一 · Agent Card 共创（官方赛题 **09 · 文档对外分享前的隐私检查**）
- **复用开源资产**：[`fatedawn/dsh-ops-skill`](https://github.com/fatedawn/dsh-ops-skill) 脱敏基线规范 + 内置确定性隐私引擎 `privacy_audit.py`
- **开源仓库（含一键复现测试）**：https://github.com/fatedawn/qwenpaw-plugins-2026

## 自动化复现命令
```bash
git clone https://github.com/fatedawn/qwenpaw-plugins-2026.git
cd qwenpaw-plugins-2026
pytest -v tests/test_all_agent_cards.py -k card2
```

---

## 案例 1：混合运维/售前文档全量脱敏与 18 位订单号抗误杀

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 对外分享排障纪要时既要彻底清除身份证、手机号、邮箱、内网 IP、数据库账密、API Key 与客户名，又不能把普通的 18 位订单号误杀。 |
| **输入** | 含 GB 11643-1999 标准测试身份证 `11010519491231002X`、普通 18 位订单流水号 `202612230000123456`、手机号、邮箱、内网 IP、`postgres://admin:S3cr3tPass!@10.0.4.12:5432/prod`、`sk-test998877665544332211` 与客户名 `星辰量子科技` 的文本。 |
| **操作步骤** | 运行 `python skills/privacy-redaction-audit/scripts/privacy_audit.py --output case1_redacted.md --custom-terms "星辰量子科技"`。 |
| **预期结果** | 1. 精准保留普通订单号 `202612230000123456`（不误杀）；<br>2. 全部 7 类敏感项与自定义客户名被替换为 `[CN_ID_CARD_1]`、`[CUSTOM_TERM_1]` 等占位符；<br>3. 二次复检 `safe_to_share=true, residual_leak_count=0`，且审计 JSON 不回显明文。 |
| **实际运行结果** | 退出码 `0`，普通 18 位订单号完整保留，7 类敏感项 0 残留，审计报告无明文泄漏。 |

---

## 案例 2：语义一致占位符关联保真

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 若将同一手机号或同一内网 IP 每次都替换成 `[REDACTED]`，外部接收方将无法判断两次告警是否来自同一节点。 |
| **输入** | 含同一内网 IP `10.20.30.40` 与同一手机号 `13912345678` 各出现 2 次的会议纪要。 |
| **操作步骤** | 运行 `privacy_audit.py` 并检查输出统计与脱敏副本。 |
| **预期结果** | `total_findings=4, unique_entities=2`，副本中 `[INTERNAL_IP_1]` 出现 2 次、`[CN_PHONE_1]` 出现 2 次。 |
| **实际运行结果** | 实测 `total_findings=4, unique_entities=2`，占位符全文一致性 100%。 |

---

## 案例 3：公开技术文档零误伤

| 环节 | 内容 |
| --- | --- |
| **要解决的问题** | 验证工具对不含敏感信息的公开技术文档不会产生误报或破坏排版。 |
| **输入** | 仅包含公开版本号 `v2.3.1`、GitHub URL 与普通 18 位参考号 `902612230000999999` 的 Markdown。 |
| **操作步骤** | 运行 `privacy_audit.py`。 |
| **预期结果** | `total_findings=0, unchanged=true`（`original_sha256 == redacted_sha256`）。 |
| **实际运行结果** | 实测 0 误报，原文与输出 SHA-256 逐字节一致。 |
