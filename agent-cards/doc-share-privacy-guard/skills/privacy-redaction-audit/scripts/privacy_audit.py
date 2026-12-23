#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency deterministic document privacy scanner, consistent redactor, and zero-leak verifier.

Combines fatedawn/dsh-ops-skill redacted-baseline discipline with GB 11643-1999
mainland ID validation, Luhn bank-card validation, 7-class secret/credential
detection, and two-pass residual leak verification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any


ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
ID_CHECK_MAP = "10X98765432"


def is_valid_cn_id18(code: str) -> bool:
    s = code.upper()
    if not re.fullmatch(r"[1-9]\d{5}(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[0-9X]", s):
        return False
    total = sum(int(s[i]) * ID_WEIGHTS[i] for i in range(17))
    return ID_CHECK_MAP[total % 11] == s[17]


def is_valid_luhn(digits: str) -> bool:
    clean = re.sub(r"[\s-]", "", digits)
    if not clean.isdigit() or not (16 <= len(clean) <= 19):
        return False
    # Reject trivial repeating sequences
    if len(set(clean)) <= 2:
        return False
    total = 0
    rev = clean[::-1]
    for i, ch in enumerate(rev):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _mask_preview(kind: str, raw: str) -> str:
    if kind in ("PEM_PRIVATE_KEY", "API_KEY", "JWT_TOKEN", "BEARER_TOKEN", "URL_CREDENTIAL", "CREDENTIAL_KV"):
        return f"<REDACTED:{kind}>"
    s = raw.strip()
    if len(s) <= 4:
        return "****"
    if kind == "EMAIL" and "@" in s:
        user, dom = s.split("@", 1)
        return f"{user[:2]}***@{dom}"
    if kind in ("CN_PHONE", "CN_ID_CARD", "BANK_CARD"):
        return f"{s[:3]}****{s[-4:]}"
    if kind == "INTERNAL_IP":
        parts = s.split(".")
        return f"{parts[0]}.{parts[1]}.*.*"
    return f"{s[:1]}***{s[-1:]}"


RULES: tuple[tuple[str, str, re.Pattern[str], Any], ...] = (
    (
        "PEM_PRIVATE_KEY",
        "CRITICAL",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
        None,
    ),
    (
        "URL_CREDENTIAL",
        "CRITICAL",
        re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:[^/\s@]+@[^\s\"'<>]+"),
        None,
    ),
    (
        "API_KEY",
        "CRITICAL",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_\-]{12,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|"
            r"github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_\-]{16,}|"
            r"AIza[0-9A-Za-z_\-]{20,}|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|"
            r"xox[baprs]-[0-9A-Za-z\-]{10,}|npm_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_\-]{20,})\b"
        ),
        None,
    ),
    (
        "JWT_TOKEN",
        "CRITICAL",
        re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"),
        None,
    ),
    (
        "BEARER_TOKEN",
        "HIGH",
        re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-]{16,}"),
        None,
    ),
    (
        "CREDENTIAL_KV",
        "HIGH",
        re.compile(
            r"(?i)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
            r"password|passwd|db_pass|secret_key)\s*[:=]\s*[\"']?[^\s\"'`,;&]{6,}[\"']?"
        ),
        None,
    ),
    (
        "CN_ID_CARD",
        "HIGH",
        re.compile(r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[0-9Xx](?!\d)"),
        is_valid_cn_id18,
    ),
    (
        "BANK_CARD",
        "HIGH",
        re.compile(r"(?<!\d)(?:62|4\d|5[1-5])\d{14,17}(?!\d)"),
        is_valid_luhn,
    ),
    (
        "CN_PHONE",
        "MEDIUM",
        re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)"),
        None,
    ),
    (
        "EMAIL",
        "MEDIUM",
        re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
        None,
    ),
    (
        "INTERNAL_IP",
        "LOW",
        re.compile(
            r"(?<!\d)(?:10(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}|"
            r"172\.(?:1[6-9]|2\d|3[0-1])(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2}|"
            r"192\.168(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){2})(?!\d)"
        ),
        None,
    ),
)


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def scan_and_redact(text: str, *, custom_terms: list[str] | None = None) -> dict[str, Any]:
    """Scan text, apply consistent placeholders, and run a mandatory second-pass verification."""
    orig_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    matches: list[tuple[int, int, str, str, str]] = []  # (start, end, kind, severity, raw)

    for kind, severity, pat, validator in RULES:
        for m in pat.finditer(text):
            raw = m.group(0)
            if validator is not None and not validator(raw):
                continue
            matches.append((m.start(), m.end(), kind, severity, raw))

    for term in custom_terms or []:
        t = term.strip()
        if len(t) < 2:
            continue
        for m in re.finditer(re.escape(t), text):
            matches.append((m.start(), m.end(), "CUSTOM_TERM", "MEDIUM", m.group(0)))

    # Resolve overlaps: prefer earlier start, then longer span
    matches.sort(key=lambda x: (x[0], -(x[1] - x[0])))
    selected: list[tuple[int, int, str, str, str]] = []
    last_end = -1
    for item in matches:
        if item[0] >= last_end:
            selected.append(item)
            last_end = item[1]

    # Assign consistent semantic placeholders per (kind, normalized_value)
    counters: dict[str, int] = {}
    value_to_placeholder: dict[tuple[str, str], str] = {}
    findings: list[dict[str, Any]] = []
    out_parts: list[str] = []
    cursor = 0

    for start, end, kind, severity, raw in selected:
        out_parts.append(text[cursor:start])
        norm_key = (kind, raw.strip())
        if norm_key not in value_to_placeholder:
            counters[kind] = counters.get(kind, 0) + 1
            value_to_placeholder[norm_key] = f"[{kind}_{counters[kind]}]"
        placeholder = value_to_placeholder[norm_key]

        # Preserve key name for CREDENTIAL_KV so config stays readable
        if kind == "CREDENTIAL_KV" and re.search(r"[:=]", raw):
            sep = "=" if "=" in raw else ":"
            k_part = raw.split(sep, 1)[0].strip()
            replacement = f"{k_part}{sep}{placeholder}"
        elif kind == "BEARER_TOKEN":
            replacement = f"Bearer {placeholder}"
        else:
            replacement = placeholder

        out_parts.append(replacement)
        cursor = end
        findings.append({
            "kind": kind,
            "severity": severity,
            "line": _line_of(text, start),
            "placeholder": placeholder,
            "masked_preview": _mask_preview(kind, raw),
        })

    out_parts.append(text[cursor:])
    redacted_text = "".join(out_parts)
    redacted_sha = hashlib.sha256(redacted_text.encode("utf-8")).hexdigest()

    # Pass 2: mandatory zero-leak residual check on redacted_text
    residual = 0
    for kind, _, pat, validator in RULES:
        for m in pat.finditer(redacted_text):
            raw = m.group(0)
            if validator is not None and not validator(raw):
                continue
            # Ignore placeholders themselves like key=[CREDENTIAL_KV_1]
            if re.search(r"\[[A-Z_]+_\d+\]", raw):
                continue
            residual += 1
    for term in custom_terms or []:
        t = term.strip()
        if len(t) >= 2 and t in redacted_text:
            residual += 1

    by_severity: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for f in findings:
        by_severity[f["severity"]] = by_severity.get(f["severity"], 0) + 1
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1

    return {
        "safe_to_share": residual == 0,
        "total_findings": len(findings),
        "unique_entities": len(value_to_placeholder),
        "residual_leak_count": residual,
        "by_severity": by_severity,
        "by_kind": by_kind,
        "original_sha256": orig_sha,
        "redacted_sha256": redacted_sha,
        "unchanged": orig_sha == redacted_sha,
        "findings": findings,
        "redacted_text": redacted_text,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic pre-share document privacy audit & consistent redactor")
    ap.add_argument("--input", help="Input document path (reads stdin if omitted)")
    ap.add_argument("--output", help="Optional path to write redacted shareable copy")
    ap.add_argument("--report-json", help="Optional path to write audit report JSON (without raw secrets)")
    ap.add_argument("--custom-terms", default="", help="Comma-separated internal customer/project names to redact")
    args = ap.parse_args(argv)

    raw_text = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    terms = [x.strip() for x in args.custom_terms.split(",") if x.strip()]
    res = scan_and_redact(raw_text, custom_terms=terms)

    if args.output:
        Path(args.output).write_text(res["redacted_text"], encoding="utf-8")

    summary = {k: v for k, v in res.items() if k != "redacted_text"}
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if res["safe_to_share"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
