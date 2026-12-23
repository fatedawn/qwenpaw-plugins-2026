# -*- coding: utf-8 -*-
"""QwenPaw SDK 1.2 plugin: Context Baton · Long-Session Rollover & Token Saver.

Ported from fatedawn/context-baton (v1.3.1, ★5, MIT).
Provides 4 native tools, /baton command, standing prompt policy, and doctor check
with ZERO third-party dependencies and workspace-isolated persistence.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
import json
from typing import Any

from qwenpaw.plugins import PluginContext
from qwenpaw.plugins.commands import CommandContext, CommandResult, CommandSpec
from qwenpaw.plugins.doctor import DOCTOR, DoctorSpec
from qwenpaw.plugins.prompts import PromptSpec
from qwenpaw.plugins.tools import ToolContext, ToolResult, ToolSpec

from .baton_core import (
    DEFAULT_COOLDOWN_SEC,
    check_rotation_guard,
    classify_session_output,
    compute_baton_sha256,
    estimate_rollover_savings,
    estimate_tokens,
    format_single_line_cli_prompt,
    redact_deep,
    render_cold_start_prompt,
    scan_secret_leaks,
    utc_now,
    utc_now_ts,
)


BATON_STANDING_PROMPT = """# Context Baton Rollover Policy
When a task spans many turns or context grows past ~25,000 tokens:
1. Call `baton_inspect_budget` to check rollover safety and quantify token savings.
2. When safe to roll over, call `baton_seal_checkpoint` to save a secret-redacted, SHA-256 verified handoff packet (goal, hard constraints, verified decisions, modified files, open risks, exact next action).
3. Verify zero constraint drift and zero secret leakage with `baton_verify_fidelity` before switching to a fresh session via `baton_resume_handoff`.
"""

STATE_FILE = "baton_registry.json"


class ContextBatonPlugin:
    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def _load_state(self, context: ToolContext | CommandContext) -> dict[str, Any]:
        data = await context.storage.aread_json(STATE_FILE, None)
        if not isinstance(data, dict):
            return {"batons": {}, "history": [], "cumulative_saved_tokens": 0}
        data.setdefault("batons", {})
        data.setdefault("history", [])
        data.setdefault("cumulative_saved_tokens", 0)
        return data

    async def inspect_budget(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        transcript = str(arguments.get("transcript") or "")
        explicit_tokens = arguments.get("current_context_tokens")
        if explicit_tokens is not None and int(explicit_tokens) > 0:
            before_tokens = int(explicit_tokens)
        else:
            before_tokens = estimate_tokens(transcript)
        target_handoff_tokens = int(arguments.get("target_handoff_tokens", 1100))
        turns_remaining = int(arguments.get("turns_remaining", 12))
        cache_hit_pct = float(arguments.get("cache_hit_pct", 0.0))
        threshold_tokens = int(arguments.get("rollover_threshold_tokens", 24000))

        fsm = classify_session_output(transcript)
        savings = estimate_rollover_savings(
            before_context_tokens=before_tokens,
            after_context_tokens=target_handoff_tokens,
            turns_remaining=turns_remaining,
            cache_hit_pct=cache_hit_pct,
        )

        if not fsm["safe_to_rollover"]:
            recommendation = "WAIT_UNSAFE_STATE"
            explanation = f"Session FSM is '{fsm['state']}' ({fsm['reason']}); do NOT roll over until quiescent."
        elif before_tokens >= threshold_tokens and savings["reduction_pct"] >= 45.0:
            recommendation = "ROLLOVER_RECOMMENDED"
            explanation = (
                f"Context ({before_tokens:,} tokens) exceeds threshold ({threshold_tokens:,}); "
                f"rolling over cuts per-turn context by {savings['reduction_pct']}% "
                f"(~{savings['effective_saved_tokens']:,} effective tokens saved over {turns_remaining} turns)."
            )
        else:
            recommendation = "KEEP_CURRENT"
            explanation = (
                f"Context ({before_tokens:,} tokens) is below rollover threshold ({threshold_tokens:,}) "
                f"or reduction ({savings['reduction_pct']}%) is modest."
            )

        out = {
            "recommendation": recommendation,
            "explanation": explanation,
            "session_fsm": fsm,
            "savings_estimate": savings,
            "rollover_threshold_tokens": threshold_tokens,
        }
        context.logger.info("baton_inspect_budget", fields={"recommendation": recommendation, "before": before_tokens})
        return ToolResult.text(json.dumps(out, ensure_ascii=False, indent=2))

    async def seal_checkpoint(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        source_session_id = str(arguments.get("source_session_id") or context.session_id or "default-session").strip()
        goal = str(arguments.get("goal") or "").strip()
        next_step = str(arguments.get("next_step") or "").strip()
        if not goal or not next_step:
            return ToolResult.text("Error: both 'goal' and 'next_step' are required.", is_error=True)

        raw_body = {
            "source_session_id": source_session_id,
            "goal": goal,
            "constraints": [str(x).strip() for x in (arguments.get("constraints") or []) if str(x).strip()],
            "verified_decisions": [str(x).strip() for x in (arguments.get("verified_decisions") or []) if str(x).strip()],
            "modified_files": [str(x).strip() for x in (arguments.get("modified_files") or []) if str(x).strip()],
            "open_risks": [str(x).strip() for x in (arguments.get("open_risks") or []) if str(x).strip()],
            "git_summary": str(arguments.get("git_summary") or "").strip(),
            "next_step": next_step,
        }
        before_tokens = int(arguments.get("before_context_tokens", 0))
        turns_remaining = int(arguments.get("turns_remaining", 10))
        cooldown_sec = float(arguments.get("cooldown_sec", DEFAULT_COOLDOWN_SEC))
        force_retry = bool(arguments.get("force_retry", False))

        redacted_body, redaction_hits = redact_deep(raw_body)
        now_iso = utc_now()
        now_ts = utc_now_ts()

        async with self._locks[context.workspace_id]:
            state = await self._load_state(context)
            guard = check_rotation_guard(
                source_session_id=source_session_id,
                history=state["history"],
                now_ts=now_ts,
                cooldown_sec=cooldown_sec,
                force_retry=force_retry,
            )
            if not guard["ok"]:
                return ToolResult.text(
                    json.dumps({"sealed": False, "rotation_guard": guard}, ensure_ascii=False, indent=2),
                    is_error=True,
                )

            digest = compute_baton_sha256(redacted_body)
            seq = len(state["history"]) + 1
            baton_id = f"baton-{seq:03d}-{digest[:8]}"
            packet = {
                "baton_id": baton_id,
                "sealed_at": now_iso,
                "sha256": digest,
                "redactions_applied": redaction_hits,
                "body": redacted_body,
            }
            cold_prompt = render_cold_start_prompt(packet)
            after_tokens = estimate_tokens(cold_prompt)
            savings = estimate_rollover_savings(
                before_context_tokens=before_tokens,
                after_context_tokens=after_tokens,
                turns_remaining=turns_remaining,
            )
            packet["after_context_tokens"] = after_tokens
            packet["savings_estimate"] = savings

            state["batons"][baton_id] = packet
            state["history"].append({
                "baton_id": baton_id,
                "source_session_id": source_session_id,
                "sealed_at": now_iso,
                "created_ts": now_ts,
                "sha256": digest,
                "after_context_tokens": after_tokens,
                "effective_saved_tokens": savings["effective_saved_tokens"],
            })
            state["cumulative_saved_tokens"] = int(state.get("cumulative_saved_tokens", 0)) + savings["effective_saved_tokens"]
            await context.storage.awrite_json(STATE_FILE, state)
            await context.storage.awrite_bytes(f"handoffs/{baton_id}.md", cold_prompt.encode("utf-8"))

        out = {
            "sealed": True,
            "baton_id": baton_id,
            "sha256": digest,
            "sealed_at": now_iso,
            "redactions_applied": redaction_hits,
            "after_context_tokens": after_tokens,
            "savings_estimate": savings,
            "cumulative_saved_tokens": state["cumulative_saved_tokens"],
            "handoff_file": str(context.storage.path(f"handoffs/{baton_id}.md")),
        }
        context.logger.info("baton_seal_checkpoint", fields={"baton_id": baton_id, "redactions": sum(redaction_hits.values())})
        return ToolResult.text(json.dumps(out, ensure_ascii=False, indent=2))

    async def verify_fidelity(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        baton_id = str(arguments.get("baton_id") or "").strip()
        required_constraints = [str(x).strip() for x in (arguments.get("required_constraints") or []) if str(x).strip()]
        required_files = [str(x).strip() for x in (arguments.get("required_files") or []) if str(x).strip()]

        async with self._locks[context.workspace_id]:
            state = await self._load_state(context)
            if not baton_id and state["history"]:
                baton_id = state["history"][-1]["baton_id"]
            packet = state["batons"].get(baton_id)

        if not packet:
            return ToolResult.text(f"Error: baton '{baton_id}' not found in workspace storage.", is_error=True)

        body = packet["body"]
        recomputed_sha = compute_baton_sha256(body)
        sha_valid = recomputed_sha == packet.get("sha256")

        packet_blob = json.dumps(body, ensure_ascii=False).lower()
        missing_constraints = [c for c in required_constraints if c.lower() not in packet_blob]
        recorded_files_lower = {f.lower() for f in body.get("modified_files") or []}
        missing_files = [f for f in required_files if f.lower() not in recorded_files_lower and f.lower() not in packet_blob]
        secret_leaks = scan_secret_leaks(json.dumps(body, ensure_ascii=False))

        total_checks = 2 + len(required_constraints) + len(required_files)
        passed_checks = (
            (1 if sha_valid else 0)
            + (1 if not secret_leaks else 0)
            + (len(required_constraints) - len(missing_constraints))
            + (len(required_files) - len(missing_files))
        )
        fidelity_score = round((passed_checks / max(1, total_checks)) * 100.0, 1)
        passed = sha_valid and not secret_leaks and not missing_constraints and not missing_files

        out = {
            "baton_id": baton_id,
            "passed": passed,
            "fidelity_score_pct": fidelity_score,
            "sha256_integrity_valid": sha_valid,
            "secret_leaks_found": secret_leaks,
            "missing_constraints": missing_constraints,
            "missing_files": missing_files,
            "constraint_count": len(body.get("constraints") or []),
            "decision_count": len(body.get("verified_decisions") or []),
            "modified_file_count": len(body.get("modified_files") or []),
        }
        return ToolResult.text(json.dumps(out, ensure_ascii=False, indent=2))

    async def resume_handoff(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        baton_id = str(arguments.get("baton_id") or "").strip()
        single_line_cli = bool(arguments.get("single_line_cli", False))

        async with self._locks[context.workspace_id]:
            state = await self._load_state(context)
            if not baton_id and state["history"]:
                baton_id = state["history"][-1]["baton_id"]
            packet = state["batons"].get(baton_id)

        if not packet:
            return ToolResult.text(f"Error: baton '{baton_id}' not found.", is_error=True)

        if compute_baton_sha256(packet["body"]) != packet.get("sha256"):
            return ToolResult.text(f"Error: SHA-256 integrity mismatch on baton '{baton_id}'!", is_error=True)

        prompt = render_cold_start_prompt(packet)
        if single_line_cli:
            cli_prompt = format_single_line_cli_prompt(prompt)
            return ToolResult.text(json.dumps({"baton_id": baton_id, **cli_prompt}, ensure_ascii=False, indent=2))
        return ToolResult.text(prompt)

    async def baton_command(self, context: CommandContext, args: str) -> CommandResult:
        sub = (args or "status").strip().lower()
        async with self._locks[context.workspace_id]:
            state = await self._load_state(context)
        hist = state["history"]
        if not hist:
            return CommandResult.message("No Context Baton checkpoints sealed yet in this workspace.")
        if sub == "latest":
            latest = state["batons"][hist[-1]["baton_id"]]
            return CommandResult.message(render_cold_start_prompt(latest))
        lines = [
            f"# Context Baton Workspace Status",
            f"- Total checkpoints sealed: **{len(hist)}**",
            f"- Cumulative effective tokens saved: **{state.get('cumulative_saved_tokens', 0):,}**",
            f"- Latest baton: `{hist[-1]['baton_id']}` (sealed `{hist[-1]['sealed_at']}`, `{hist[-1]['after_context_tokens']}` tokens)",
        ]
        return CommandResult.message("\n".join(lines))

    def register(self, context: PluginContext) -> None:
        context.register_extension(
            DOCTOR,
            DoctorSpec(
                "context-baton-handoff",
                lambda call: ["Context Baton SDK 1.2 plugin active (FSM + secret redactor + SHA-256 checkpoints)."],
            ),
        )
        context.register_prompt(
            PromptSpec(
                name="context-baton:policy",
                text=BATON_STANDING_PROMPT,
                priority=90,
            )
        )
        context.register_command(
            CommandSpec(
                name="baton",
                handler=self.baton_command,
                aliases=("handoff",),
                help_text="Inspect Context Baton checkpoints (`/baton status` or `/baton latest`).",
            )
        )
        context.register_tool(
            ToolSpec(
                name="baton_inspect_budget",
                description=(
                    "Inspect session context bloat, run the deterministic session FSM to check rollover safety "
                    "(blocks PROCESSING, WAITING_USER_ANSWER, ERROR, unclosed code fences), and calculate exact "
                    "token savings over remaining turns."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "transcript": {"type": "string", "description": "Recent terminal or conversation transcript text."},
                        "current_context_tokens": {"type": "integer", "minimum": 0, "description": "Optional known context token count (estimated from transcript if omitted)."},
                        "target_handoff_tokens": {"type": "integer", "minimum": 100, "maximum": 10000, "default": 1100},
                        "turns_remaining": {"type": "integer", "minimum": 1, "maximum": 200, "default": 12},
                        "cache_hit_pct": {"type": "number", "minimum": 0, "maximum": 95, "default": 0},
                        "rollover_threshold_tokens": {"type": "integer", "minimum": 1000, "default": 24000},
                    },
                    "additionalProperties": False,
                },
                handler=self.inspect_budget,
                enabled=True,
                tool_type="internal",
                icon="🧮",
            )
        )
        context.register_tool(
            ToolSpec(
                name="baton_seal_checkpoint",
                description=(
                    "Auto-redact API keys/JWTs/PEMs/passwords, enforce anti-duplicate & cooldown rotation guards, "
                    "and persist a SHA-256 sealed Baton Handoff Packet into workspace storage."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "source_session_id": {"type": "string", "description": "Identifier of the session being handed off."},
                        "goal": {"type": "string", "description": "Primary task objective."},
                        "constraints": {"type": "array", "items": {"type": "string"}, "description": "Hard non-negotiable constraints."},
                        "verified_decisions": {"type": "array", "items": {"type": "string"}, "description": "Completed milestones and verified facts."},
                        "modified_files": {"type": "array", "items": {"type": "string"}, "description": "List of modified/created file paths."},
                        "open_risks": {"type": "array", "items": {"type": "string"}, "description": "Remaining risks, blockers, or pending approvals."},
                        "git_summary": {"type": "string", "description": "Optional branch/commit/dirty-tree summary."},
                        "next_step": {"type": "string", "description": "Exact first action the fresh session must take."},
                        "before_context_tokens": {"type": "integer", "minimum": 0, "default": 0},
                        "turns_remaining": {"type": "integer", "minimum": 1, "default": 10},
                        "cooldown_sec": {"type": "number", "minimum": 0, "default": 45},
                        "force_retry": {"type": "boolean", "default": False},
                    },
                    "required": ["goal", "next_step"],
                    "additionalProperties": False,
                },
                handler=self.seal_checkpoint,
                enabled=True,
                tool_type="file",
                icon="🏃",
            )
        )
        context.register_tool(
            ToolSpec(
                name="baton_verify_fidelity",
                description=(
                    "Verify a sealed Baton Handoff Packet's SHA-256 integrity, confirm zero residual secret leaks, "
                    "and check that all required hard constraints and modified files survived compression."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "baton_id": {"type": "string", "description": "Baton ID to verify (defaults to latest sealed baton)."},
                        "required_constraints": {"type": "array", "items": {"type": "string"}},
                        "required_files": {"type": "array", "items": {"type": "string"}},
                    },
                    "additionalProperties": False,
                },
                handler=self.verify_fidelity,
                enabled=True,
                tool_type="internal",
                icon="🛡️",
            )
        )
        context.register_tool(
            ToolSpec(
                name="baton_resume_handoff",
                description=(
                    "Verify SHA-256 integrity and emit a compact cold-start continuation prompt (or Windows-safe "
                    "single-line CLI prompt) from a saved Baton checkpoint."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "baton_id": {"type": "string", "description": "Baton ID to resume (defaults to latest)."},
                        "single_line_cli": {"type": "boolean", "default": False, "description": "Collapse into a Windows .cmd/.bat-safe single-line prompt."},
                    },
                    "additionalProperties": False,
                },
                handler=self.resume_handoff,
                enabled=True,
                tool_type="internal",
                icon="🔄",
            )
        )


plugin = ContextBatonPlugin()
