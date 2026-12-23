---
name: doc-share-privacy-guard
description: 文档对外分享前隐私检查与无损脱敏专家（QwenPaw 大赛赛道一 · 赛题 09「文档对外分享前的隐私检查」）。复用开源项目 fatedawn/dsh-ops-skill 脱敏基线规范，内置零依赖确定性扫描器（含 GB 11643-1999 身份证校验、Luhn 银行卡校验、7 类密钥/凭据、手机号/邮箱/内网 IP 与自定义敏感词脱敏及二次零残留复检）。
framework: qwenpaw
license: MIT
models:
  - name: Qwen/Qwen3.5-397B-A17B
system_files:
  - SOUL.md
  - AGENTS.md
skills:
  - name: privacy-redaction-audit
    description: 文档对外分享前确定性隐私/密钥扫描、可逆占位符脱敏与零残留复检引擎（零第三方依赖）。
---

# 文档对外分享前隐私检查与脱敏专家（`doc-share-privacy-guard`）

> 对应 QwenPaw 开发大赛赛道一官方参考赛题 **09 · 文档对外分享前的隐私检查**：*识别敏感内容，为对外分享生成脱敏副本。*  
> 安全基线方法论复用自开源项目 [`fatedawn/dsh-ops-skill`](https://github.com/fatedawn/dsh-ops-skill)（MIT，`Capture redacted baseline → Audit → Minimal reversible redaction → Verify zero residual leaks`）。

## 核心特性

1. **算法级抗误报检测（零依赖 Python 引擎 `privacy_audit.py`）**：
   - **中国大陆 18 位身份证号**：严格校验 GB 11643-1999 Mod-11-2 校验码，避免把普通 18 位订单号/流水号误杀；
   - **银行卡号**：严格通过 Luhn 校验，精准识别 16–19 位银行卡号；
   - **云与代码凭据（7 大类）**：PEM 私钥块、URL 内嵌账号密码、API Key（`sk-`/`ghp_`/`AIza`/`AKIA`/`xox`/`pypi-` 等）、JWT、Bearer Token、配置键值对（`password`/`secret`/`cookie`/`token`）；
   - **个人与企业内网信息**：中国手机号、电子邮箱、RFC 1918 内网 IPv4（`10.x`/`172.16-31.x`/`192.168.x`）、自定义内部客户名/项目代号列表。
2. **语义保真脱敏副本（Semantic Consistent Placeholders）**：同一实体在全文映射到一致占位符（如 `[PHONE_1]`、`[ID_CARD_1]`、`[INTERNAL_IP_1]`、`[CUSTOMER_1]`），对外分享时上下文逻辑依然清晰可读，且**审计报告绝不回显原始敏感明文**（仅显示脱敏摘要、类别、行号与前后文定位）。
3. **强制二次零残留复检（Two-Pass Zero-Leak Verification）**：生成脱敏副本后自动对副本再跑一遍全量扫描，确认 `residual_leak_count == 0` 并附原文与脱敏副本的 SHA-256 指纹。

## 3 个可复现验收案例

- **案例 1（混合运维故障单 / 售前方案文档全量脱敏）**：输入含有效 18 位身份证号、普通 18 位订单号（干扰项）、手机号、邮箱、内网 IP、`postgres://` 数据库密码、`sk-` API Key 与指定客户名的文档；脚本精准放行普通订单号，脱敏全部 7 类真敏感项，复检 `residual_leak_count == 0`。
- **案例 2（一致性占位符保留文档可读性）**：输入同一手机号与同一内网 IP 在文档第 2 行与第 9 行重复出现 2 次的会议纪要；验证脱敏副本中两次均映射为 `[PHONE_1]` 与 `[INTERNAL_IP_1]`，不破坏排查关联关系。
- **案例 3（合规免脱敏公开技术文档零误伤）**：输入仅含公开版本号、公开域名、示例代码和普通 18 位流水号的公开文档；验证 `total_findings == 0`，原文逐字节不变（`original_sha256 == redacted_sha256`）。
