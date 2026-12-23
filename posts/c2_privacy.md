# 【QwenPaw Agent Card】文档对外分享前隐私检查与脱敏专家：算法防误杀 + 语义一致占位符 + 二次零残留复检

对应 QwenPaw 开发大赛赛道一官方赛题 **09 · 文档对外分享前的隐私检查**（*识别敏感内容，为对外分享生成脱敏副本*）。

本 Agent Card 复用开源项目 [`fatedawn/dsh-ops-skill`](https://github.com/fatedawn/dsh-ops-skill)（MIT）的脱敏基线安全方法论，内置零第三方依赖的确定性 Python 扫描与脱敏引擎 `privacy_audit.py`，在把故障单、会议纪要、售前方案或配置文件发给外部之前，自动完成「体检 → 无损脱敏 → 二次零残留复检」闭环。

## 核心特性

1. **算法级抗误报扫描**：
   - 中国大陆 18 位身份证号通过 **GB 11643-1999 Mod-11-2 校验码**，避免把普通 18 位订单号/流水号误杀；
   - 银行卡号通过 **Luhn 校验**；
   - 覆盖 7 类高危密钥/凭据（PEM 私钥、URL 内嵌账密、`sk-/ghp_/AIza/AKIA/xox/pypi-` API Key、JWT、Bearer、配置键值对）+ 手机号、邮箱、RFC 1918 内网 IPv4 与 `--custom-terms` 自定义客户/项目词。
2. **语义一致占位符 + 零明文审计单**：同一实体全文映射至一致占位符（如 `[INTERNAL_IP_1]`、`[CN_PHONE_1]`），保持文档排障与阅读逻辑完整；审计报告绝不回显原始敏感明文。
3. **强制二次零残留复检**：对脱敏副本重跑全量扫描，确认 `residual_leak_count == 0` 并输出原文与副本 SHA-256 指纹。

## 3 个可复现验收案例

1. **混合运维/售前文档全量脱敏与 18 位订单号抗误杀**：混入合法校验 18 位身份证、普通 18 位订单号、手机号、邮箱、内网 IP、`postgres://` 账密、`sk-` Key 与自定义客户名 → 精准放行普通订单号，脱敏全部 7 类敏感项，`residual_leak_count == 0`。
2. **语义一致占位符关联保真**：同一内网 IP 与手机号重复出现 2 次 → `total_findings=4, unique_entities=2`，两处稳定映射为同一编号占位符。
3. **公开技术文档零误伤**：仅含公开版本号、域名与普通流水号的文档 → `total_findings == 0` 且 `original_sha256 == redacted_sha256`。

- 魔搭 AgentHub 一键导入链接：[https://www.modelscope.cn/agents/dragon43pp/doc-share-privacy-guard](https://www.modelscope.cn/agents/dragon43pp/doc-share-privacy-guard)
- GitHub 源码与自动化测试：[https://github.com/fatedawn/qwenpaw-plugins-2026](https://github.com/fatedawn/qwenpaw-plugins-2026)
