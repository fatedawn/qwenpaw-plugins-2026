# -*- coding: utf-8 -*-
"""Core session FSM, secret redactor, rotation guard & token-savings engine.

Faithfully ported from fatedawn/context-baton (v1.3.1, MIT):
- handoff-guard.mjs: redactSecrets, checkRotation, estimateRolloverSavings,
  validateHandoffPromptArg, formatSingleLineHandoffPrompt
- session-fsm.mjs: classifySessionOutput (ANSI strip, fenced-code exclusion,
  unclosed-fence guard, PROCESSING/WAITING_USER_ANSWER/ERROR/IDLE detection)
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
import re
from typing import Any


GIB = 1024 ** 3
DEFAULT_COOLDOWN_SEC = 45.0
DEFAULT_PENDING_TTL_SEC = 900.0
DEFAULT_MAX_CLI_PROMPT_CHARS = 4000

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})")
RULE_LINE_RE = re.compile(r"^[\u2500\u2501\-=_]{6,}$")
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
WORD_RE = re.compile(r"[A-Za-z0-9_]+")

# Exact secret patterns from context-baton/src/handoff-guard.mjs
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "private_key_pem",
        re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"),
        "<REDACTED_PRIVATE_KEY>",
    ),
    (
        "url_credentials",
        re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^/\s:@]+):([^/\s@]+)@"),
        r"\1<REDACTED>:<REDACTED>@",
    ),
    (
        "provider_api_key",
        re.compile(
            r"\b(sk-[A-Za-z0-9_\-]{12,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|"
            r"ghs_[A-Za-z0-9]{20,}|ghu_[A-Za-z0-9]{20,}|ghr_[A-Za-z0-9]{20,}|"
            r"github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_\-]{16,}|"
            r"AIza[0-9A-Za-z_\-]{20,}|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|"
            r"xox[baprs]-[0-9A-Za-z\-]{10,}|npm_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_\-]{20,})\b"
        ),
        "<REDACTED_KEY>",
    ),
    (
        "jwt_token",
        re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"),
        "<REDACTED_JWT>",
    ),
    (
        "authorization_bearer",
        re.compile(r"(\bAuthorization\s*[:=]\s*Bearer\s+)[^\s\"'`,;]+", re.IGNORECASE),
        r"\1<REDACTED>",
    ),
    (
        "bearer_token",
        re.compile(r"(\bBearer\s+)[A-Za-z0-9._\-]{16,}", re.IGNORECASE),
        r"\1<REDACTED>",
    ),
    (
        "credential_kv",
        re.compile(
            r"(\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|id[_-]?token|"
            r"client[_-]?secret|password|passwd|secret|cookie|set-cookie)\s*[:=]\s*[\"']?)[^\s\"'`,;&]+",
            re.IGNORECASE,
        ),
        r"\1<REDACTED>",
    ),
)

PROCESSING_RE = (
    re.compile(r"^\s*[•◦⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏●○]\s*(Thinking|Working|Running|Streaming|Generating|Reasoning|Searching|Reading|Executing|Compiling|Waiting for|Esc to interrupt)", re.IGNORECASE),
    re.compile(r"\(\s*\d+[smh]?\s*•\s*esc\s+to\s+interrupt\s*\)", re.IGNORECASE),
    re.compile(r"\besc\s+to\s+(interrupt|cancel)\b", re.IGNORECASE),
    re.compile(r"^\s*[•◦]\s+\S+.*(\.\.\.|…)\s*$"),
    re.compile(r"^\s*Streaming response\b", re.IGNORECASE),
    re.compile(r"^\s*\[(thinking|working|running|streaming)\]", re.IGNORECASE),
)
WAITING_USER_RE = (
    re.compile(r"\[[yY]/[nN]\]"),
    re.compile(r"\([yY]/[nN]\)"),
    re.compile(r"\b(Do you want to|Would you like to|Allow this|Approve this|Confirm|Proceed\?)", re.IGNORECASE),
    re.compile(r"\b(Press Enter to continue|Waiting for (your |user )?(input|approval|confirmation|answer))", re.IGNORECASE),
    re.compile(r"^\s*(Allow|Deny|Approve|Reject)\b.*\?", re.IGNORECASE),
    re.compile(r"\bPermission required\b", re.IGNORECASE),
    re.compile(r"\brequires? (your )?(approval|confirmation)\b", re.IGNORECASE),
)
USAGE_LIMIT_RE = re.compile(r"\b(429|rate[ _-]?limit|usage[ _-]?limit|quota exceeded|too many requests|out of credits|hit your .*limit)\b", re.IGNORECASE)
AUTH_ERROR_RE = re.compile(r"\b(401|403|unauthorized|invalid[ _-]?api[ _-]?key|authentication failed|not logged in|token expired|login required|requires authentication)\b", re.IGNORECASE)
TRANSIENT_ERROR_RE = re.compile(
    r"\b(ECONNRESET|ETIMEDOUT|ENOTFOUND|ECONNREFUSED|502|503|504|bad gateway|service unavailable|"
    r"network error|connection (lost|reset|refused|timed out)|stream disconnected|"
    r"traceback \(most recent call last\)|unhandled (promise )?rejection|segmentation fault|panic:|fatal error)\b",
    re.IGNORECASE,
)
GENERIC_ERROR_RE = re.compile(r"^\s*(error|failed|exception|fatal|crash)[:!]\s+\S+", re.IGNORECASE)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_now_ts() -> float:
    return datetime.now(timezone.utc).timestamp()


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    cjk = len(CJK_RE.findall(text))
    non_cjk = CJK_RE.sub(" ", text)
    words = len(WORD_RE.findall(non_cjk))
    return max(1, int(math.ceil(cjk * 0.85 + words * 1.25 + len(non_cjk) * 0.04)))


def redact_secrets(text: str) -> tuple[str, dict[str, int]]:
    """Redact credentials & secrets and return (cleaned_text, hit_counts_by_kind)."""
    if not text:
        return "", {}
    cleaned = text
    hits: dict[str, int] = {}
    for kind, pattern, repl in SECRET_PATTERNS:
        cleaned, count = pattern.subn(repl, cleaned)
        if count:
            hits[kind] = hits.get(kind, 0) + count
    return cleaned, hits


def redact_deep(value: Any) -> tuple[Any, dict[str, int]]:
    totals: dict[str, int] = {}

    def walk(v: Any) -> Any:
        if isinstance(v, str):
            c, h = redact_secrets(v)
            for k, cnt in h.items():
                totals[k] = totals.get(k, 0) + cnt
            return c
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {str(k): walk(val) for k, val in v.items()}
        return v

    return walk(value), totals


def scan_secret_leaks(text: str) -> list[dict[str, Any]]:
    """Detect any unredacted secret patterns remaining in a handoff packet."""
    findings: list[dict[str, Any]] = []
    for kind, pattern, _ in SECRET_PATTERNS:
        matches = [m for m in pattern.finditer(text or "") if "<REDACTED" not in m.group(0)]
        if matches:
            # Never return raw secret values; only report kind & count
            findings.append({"kind": kind, "count": len(matches)})
    return findings


def _strip_fenced_code_blocks(lines: list[str]) -> tuple[list[str], bool]:
    out: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for line in lines:
        m = FENCE_OPEN_RE.match(line)
        if fence_char is None:
            if m:
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                continue
            out.append(line)
        else:
            if re.match(rf"^\s*{re.escape(fence_char)}{{{fence_len},}}\s*$", line):
                fence_char = None
                fence_len = 0
    return out, fence_char is not None


def _is_empty_prompt(line: str) -> bool:
    t = line.strip()
    return (
        t in ("›", ">", "❯")
        or bool(re.match(r"^[\u203a>❯]\s*$", t))
        or bool(re.match(r"^[\u203a>❯]\s*(Ask|Type|Enter)\b.*\.\.\.$", t, re.IGNORECASE))
        or bool(re.match(r"^[\u2502│]\s*[\u203a>❯]?\s*[\u2502│]$", t))
    )


def _find_trailing_idle_prompt(lines: list[str]) -> tuple[bool, str | None]:
    end = len(lines) - 1
    while end >= 0 and not lines[end].strip():
        end -= 1
    if end < 0:
        return False, None
    if RULE_LINE_RE.match(lines[end].strip()) and end >= 2:
        i = end - 1
        while i >= 0 and not lines[i].strip():
            i -= 1
        if i >= 1 and _is_empty_prompt(lines[i]) and RULE_LINE_RE.match(lines[i - 1].strip()):
            return True, "boxed"
    if _is_empty_prompt(lines[end]):
        return True, "bare"
    if end >= 2 and re.match(r"^\?\s+for\s+shortcuts", lines[end].strip(), re.IGNORECASE):
        return _find_trailing_idle_prompt(lines[:end])
    return False, None


def classify_session_output(text: str, *, tail_lines: int = 30) -> dict[str, Any]:
    """Deterministic CAO-style session FSM ported from context-baton/src/session-fsm.mjs."""
    cleaned = ANSI_RE.sub("", text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = cleaned.split("\n")
    stripped, unclosed = _strip_fenced_code_blocks(lines)
    if unclosed:
        return {
            "state": "UNKNOWN",
            "reason": "unclosed_code_fence",
            "error_kind": None,
            "prompt_style": None,
            "safe_to_rollover": False,
        }
    scan_lines = [ln for ln in stripped if not re.match(r"^\s*>\s+\S+", ln)]
    non_empty = [ln for ln in scan_lines if ln.strip()]
    if not non_empty:
        return {
            "state": "IDLE",
            "reason": "empty_transcript_ready",
            "error_kind": None,
            "prompt_style": None,
            "safe_to_rollover": True,
        }

    tail = non_empty[-tail_lines:]
    tail_text = "\n".join(tail)
    last_few = "\n".join(non_empty[-12:])

    for ln in non_empty[-10:]:
        for pat in PROCESSING_RE:
            if pat.search(ln):
                redacted_ln, _ = redact_secrets(ln.strip())
                return {
                    "state": "PROCESSING",
                    "reason": f"active_indicator:{redacted_ln[:60]}",
                    "error_kind": None,
                    "prompt_style": None,
                    "safe_to_rollover": False,
                }
    for pat in WAITING_USER_RE:
        if pat.search(last_few):
            return {
                "state": "WAITING_USER_ANSWER",
                "reason": f"awaiting_user_prompt:{pat.pattern[:40]}",
                "error_kind": None,
                "prompt_style": None,
                "safe_to_rollover": False,
            }
    if USAGE_LIMIT_RE.search(tail_text):
        return {
            "state": "ERROR",
            "reason": "usage_or_rate_limit_detected",
            "error_kind": "usage_limit",
            "prompt_style": None,
            "safe_to_rollover": False,
        }
    if AUTH_ERROR_RE.search(tail_text):
        return {
            "state": "ERROR",
            "reason": "auth_error_detected",
            "error_kind": "auth_error",
            "prompt_style": None,
            "safe_to_rollover": False,
        }
    if TRANSIENT_ERROR_RE.search(tail_text) or any(GENERIC_ERROR_RE.match(ln) for ln in tail):
        return {
            "state": "ERROR",
            "reason": "runtime_error_detected",
            "error_kind": "transient_or_runtime",
            "prompt_style": None,
            "safe_to_rollover": False,
        }

    prompt_found, style = _find_trailing_idle_prompt(scan_lines)
    if prompt_found:
        return {
            "state": "COMPLETED",
            "reason": "trailing_idle_prompt_detected",
            "error_kind": None,
            "prompt_style": style,
            "safe_to_rollover": True,
        }
    return {
        "state": "IDLE",
        "reason": "quiescent_completed_turn",
        "error_kind": None,
        "prompt_style": None,
        "safe_to_rollover": True,
    }


def estimate_rollover_savings(
    *,
    before_context_tokens: int,
    after_context_tokens: int,
    turns_remaining: int = 10,
    cache_hit_pct: float = 0.0,
) -> dict[str, Any]:
    """Exact rollover token-savings model from context-baton/src/handoff-guard.mjs."""
    before = max(0, int(before_context_tokens))
    after = max(0, int(after_context_tokens))
    turns = max(0, int(turns_remaining))
    delta_per_turn = max(0, before - after)
    raw_saved = int(round(delta_per_turn * turns))
    clamped_cache = min(0.95, max(0.0, float(cache_hit_pct) / 100.0))
    effective_weight = 1.0 - clamped_cache * 0.9
    effective_saved = int(round(raw_saved * effective_weight))
    reduction_pct = round((delta_per_turn / before) * 100.0, 1) if before > 0 else 0.0
    return {
        "before_context_tokens": before,
        "after_context_tokens": after,
        "delta_per_turn": delta_per_turn,
        "turns_remaining": turns,
        "cache_hit_pct": round(clamped_cache * 100.0, 1),
        "raw_saved_tokens": raw_saved,
        "effective_saved_tokens": effective_saved,
        "reduction_pct": reduction_pct,
    }


def check_rotation_guard(
    *,
    source_session_id: str,
    history: list[dict[str, Any]],
    now_ts: float | None = None,
    cooldown_sec: float = DEFAULT_COOLDOWN_SEC,
    force_retry: bool = False,
) -> dict[str, Any]:
    """Anti-duplicate handoff & cooldown guard ported from context-baton."""
    now = now_ts if now_ts is not None else utc_now_ts()
    src = (source_session_id or "").strip()

    if src and not force_retry:
        for h in reversed(history):
            if h.get("source_session_id") == src:
                return {
                    "ok": False,
                    "reason": "duplicate_source_session",
                    "existing_baton_id": h.get("baton_id"),
                    "message": (
                        f"Source session '{src}' was already sealed as baton '{h.get('baton_id')}'. "
                        "Resume that baton or pass force_retry=true to create a superseding checkpoint."
                    ),
                }

    if cooldown_sec > 0 and not force_retry:
        for h in reversed(history):
            ts = float(h.get("created_ts") or 0.0)
            age = now - ts
            if 0.0 <= age < cooldown_sec:
                return {
                    "ok": False,
                    "reason": "rotation_cooldown_active",
                    "retry_after_sec": round(cooldown_sec - age, 1),
                    "message": (
                        f"Rotation cooldown ({int(cooldown_sec)}s) active; "
                        f"last baton was sealed {age:.1f}s ago. Pass force_retry=true to override."
                    ),
                }

    return {"ok": True, "reason": "ok", "message": "Rotation guard passed."}


def compute_baton_sha256(packet_body: dict[str, Any]) -> str:
    canonical = json.dumps(packet_body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def format_single_line_cli_prompt(prompt: str, max_chars: int = DEFAULT_MAX_CLI_PROMPT_CHARS) -> dict[str, Any]:
    """Windows .cmd/.bat-safe single-line handoff prompt formatter."""
    collapsed = re.sub(r"\s+", " ", (prompt or "").replace("\r\n", " ").replace("\n", " ")).strip()
    if len(collapsed) > max_chars:
        return {
            "text": collapsed[:max_chars].rstrip(),
            "truncated": True,
            "original_length": len(collapsed),
            "windows_cmd_safe": True,
        }
    return {
        "text": collapsed,
        "truncated": False,
        "original_length": len(collapsed),
        "windows_cmd_safe": True,
    }


def render_cold_start_prompt(packet: dict[str, Any]) -> str:
    """Render a compact, structured cold-start handoff prompt (<1,200 tokens)."""
    body = packet["body"]
    lines = [
        f"# Context Baton Handoff (`{packet['baton_id']}`)",
        "",
        f"- **Source Session**: `{body['source_session_id']}`",
        f"- **Sealed At**: `{packet['sealed_at']}`",
        f"- **Integrity SHA-256**: `{packet['sha256'][:16]}`",
        "",
        f"## 1. Objective\n{body['goal']}",
        "",
        "## 2. Hard Constraints (MUST NOT VIOLATE)",
    ]
    for c in body.get("constraints") or ["(none specified)"]:
        lines.append(f"- {c}")

    lines.append("\n## 3. Verified Decisions & Completed Work")
    for d in body.get("verified_decisions") or ["(none specified)"]:
        lines.append(f"- {d}")

    lines.append("\n## 4. Modified Files & Workspace State")
    for f in body.get("modified_files") or ["(none recorded)"]:
        lines.append(f"- `{f}`")
    if body.get("git_summary"):
        lines.append(f"- Git state: {body['git_summary']}")

    if body.get("open_risks"):
        lines.append("\n## 5. Open Risks / Blockers")
        for r in body["open_risks"]:
            lines.append(f"- {r}")

    lines.append(f"\n## 6. Exact Next Action\n{body['next_step']}")
    return "\n".join(lines).strip() + "\n"
