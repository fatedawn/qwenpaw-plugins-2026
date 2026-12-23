---
name: privacy-redaction-audit
description: 文档对外分享前确定性隐私与密钥扫描、语义一致占位符脱敏与二次零残留复检脚本技能（复用 fatedawn/dsh-ops-skill 脱敏基线规范，零外部依赖）。
---

# `privacy-redaction-audit` 技能手册

用于对外分享文档前的自动化隐私体检与无损脱敏：

```bash
python {baseDir}/scripts/privacy_audit.py \
  --input <input.md> \
  --output <redacted.md> \
  --custom-terms "客户名A,项目代号B" \
  --report-json <audit.json>
```

## 内置检测与抗误报机制

1. **高危凭据（CRITICAL/HIGH）**：PEM 私钥、URL 内嵌账密、`sk-/ghp_/AIza/AKIA/xox/pypi-` API Key、JWT、Bearer Token、配置项账密键值对。
2. **算法校验 PII**：
   - 中国 18 位身份证号通过 **GB 11643-1999 Mod-11-2 校验码**过滤伪造/普通 18 位订单号；
   - 银行卡号通过 **Luhn 校验**过滤普通长数字；
   - 中国手机号、邮箱、RFC 1918 内网 IPv4、自定义内部敏感词。
3. **两轮零泄漏闭环**：审计 JSON 绝不回显明文；对脱敏文本二次重扫确保 `residual_leak_count == 0`。
