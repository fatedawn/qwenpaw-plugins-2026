# -*- coding: utf-8 -*-
"""QwenPaw SDK 1.2 plugin: Inline Widget Studio · Deterministic SVG & Visual Cards.

Ported from fatedawn/dsh-client-ui-show-widget (MIT) and zhixing-b2b-mcp's
deterministic CJK-safe visual architecture. Zero third-party dependencies.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
from html import escape
import json
import re
from typing import Any

from qwenpaw.plugins import PluginContext
from qwenpaw.plugins.commands import CommandContext, CommandResult, CommandSpec
from qwenpaw.plugins.doctor import DOCTOR, DoctorSpec
from qwenpaw.plugins.prompts import PromptSpec
from qwenpaw.plugins.tools import ToolContext, ToolResult, ToolSpec

from .svg_engine import (
    FONT_STACK,
    THEMES,
    render_architecture_svg,
    render_data_chart_svg,
    sanitize_widget_html,
    wrap_standalone_html,
)


WIDGET_POLICY_PROMPT = """# Visual-First Output Policy (Inline Widget Studio)
When an answer involves architecture layers, pipelines, benchmark comparisons, multi-series data, or 3+ parallel options:
- Reach proactively for `widget_render_architecture`, `widget_render_chart`, or `widget_show_card` instead of writing walls of prose or brittle ASCII art.
- All rendered SVGs and HTML cards are deterministic, CJK-safe, CSP-sanitized, and zero-CDN offline artifacts persisted in workspace storage.
- Use `widget_export_gallery` when the user wants a single shareable report combining multiple visual cards.
"""

INDEX_FILE = "widgets/index.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slugify(title: str) -> str:
    s = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff_-]+", "-", (title or "widget").strip()).strip("-")
    return (s[:40] or "widget").lower()


class InlineWidgetStudioPlugin:
    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def _save_widget_record(
        self,
        context: ToolContext,
        *,
        kind: str,
        title: str,
        subtitle: str,
        theme: str,
        inner_html: str,
        svg_text: str | None = None,
        extra_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        html_doc = wrap_standalone_html(title, inner_html, theme_name=theme, subtitle=subtitle)
        html_bytes = html_doc.encode("utf-8")
        sha = hashlib.sha256(html_bytes).hexdigest()

        async with self._locks[context.workspace_id]:
            idx = await context.storage.aread_json(INDEX_FILE, [])
            if not isinstance(idx, list):
                idx = []
            seq = len(idx) + 1
            wid = f"w{seq:03d}-{sha[:8]}"
            slug = _slugify(title)
            html_rel = f"widgets/{wid}_{slug}.html"
            await context.storage.awrite_bytes(html_rel, html_bytes)

            svg_rel = None
            svg_path = None
            if svg_text is not None:
                svg_rel = f"widgets/{wid}_{slug}.svg"
                await context.storage.awrite_bytes(svg_rel, svg_text.encode("utf-8"))
                svg_path = str(context.storage.path(svg_rel))

            record = {
                "widget_id": wid,
                "kind": kind,
                "title": title,
                "subtitle": subtitle,
                "theme": theme,
                "created_at": _utc_now(),
                "html_rel": html_rel,
                "svg_rel": svg_rel,
                "sha256": sha,
                "bytes": len(html_bytes),
                "inner_html": inner_html,
                "meta": extra_meta or {},
            }
            idx.append(record)
            await context.storage.awrite_json(INDEX_FILE, idx)

        return {
            "widget_id": wid,
            "kind": kind,
            "title": title,
            "theme": theme,
            "sha256": sha,
            "html_path": str(context.storage.path(html_rel)),
            "svg_path": svg_path,
            "bytes": len(html_bytes),
            **(extra_meta or {}),
        }

    async def render_architecture(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title") or "").strip()
        nodes = arguments.get("nodes") or []
        edges = arguments.get("edges") or []
        theme = str(arguments.get("theme") or "editorial")
        subtitle = str(arguments.get("subtitle") or "")
        if not title or not isinstance(nodes, list) or not nodes:
            return ToolResult.text("Error: 'title' and non-empty 'nodes' list are required.", is_error=True)

        rendered = render_architecture_svg(
            title=title, nodes=nodes, edges=edges, theme_name=theme, subtitle=subtitle
        )
        saved = await self._save_widget_record(
            context,
            kind="architecture_svg",
            title=title,
            subtitle=subtitle,
            theme=theme,
            inner_html=rendered["svg"],
            svg_text=rendered["svg"],
            extra_meta={
                "width": rendered["width"],
                "height": rendered["height"],
                "layer_count": rendered["layer_count"],
                "node_count": rendered["node_count"],
                "edge_count": rendered["edge_count"],
            },
        )
        context.logger.info("widget_render_architecture", fields={"widget_id": saved["widget_id"], "nodes": rendered["node_count"]})
        return ToolResult.text(json.dumps(saved, ensure_ascii=False, indent=2))

    async def render_chart(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title") or "").strip()
        chart_type = str(arguments.get("chart_type") or "bar")
        labels = [str(x) for x in (arguments.get("labels") or [])]
        series = arguments.get("series") or []
        unit = str(arguments.get("unit") or "")
        theme = str(arguments.get("theme") or "editorial")
        subtitle = str(arguments.get("subtitle") or "")
        if not title or not labels or not series:
            return ToolResult.text("Error: 'title', 'labels', and 'series' are required.", is_error=True)

        try:
            rendered = render_data_chart_svg(
                title=title,
                chart_type=chart_type,
                labels=labels,
                series=series,
                unit=unit,
                theme_name=theme,
                subtitle=subtitle,
            )
        except Exception as exc:
            return ToolResult.text(f"Error rendering chart: {exc}", is_error=True)

        saved = await self._save_widget_record(
            context,
            kind=f"chart_{rendered['chart_type']}",
            title=title,
            subtitle=subtitle,
            theme=theme,
            inner_html=rendered["svg"],
            svg_text=rendered["svg"],
            extra_meta={
                "width": rendered["width"],
                "height": rendered["height"],
                "chart_type": rendered["chart_type"],
                "series_count": rendered["series_count"],
            },
        )
        context.logger.info("widget_render_chart", fields={"widget_id": saved["widget_id"], "type": chart_type})
        return ToolResult.text(json.dumps(saved, ensure_ascii=False, indent=2))

    async def show_card(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title") or "").strip()
        widget_code = str(arguments.get("widget_code") or "").strip()
        theme = str(arguments.get("theme") or "editorial")
        subtitle = str(arguments.get("subtitle") or "")
        if not title or not widget_code:
            return ToolResult.text("Error: both 'title' and 'widget_code' are required.", is_error=True)

        clean_html, removed = sanitize_widget_html(widget_code)
        saved = await self._save_widget_record(
            context,
            kind="html_card",
            title=title,
            subtitle=subtitle,
            theme=theme,
            inner_html=clean_html,
            svg_text=None,
            extra_meta={"sanitization_removed": removed},
        )
        context.logger.info("widget_show_card", fields={"widget_id": saved["widget_id"], "removed": removed})
        return ToolResult.text(json.dumps(saved, ensure_ascii=False, indent=2))

    async def export_gallery(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        gallery_title = str(arguments.get("title") or "Visual Widget Report Gallery").strip()
        theme = str(arguments.get("theme") or "editorial")
        widget_ids = arguments.get("widget_ids")

        async with self._locks[context.workspace_id]:
            idx = await context.storage.aread_json(INDEX_FILE, [])
            if not isinstance(idx, list):
                idx = []

        if widget_ids:
            wanted = set(str(w) for w in widget_ids)
            selected = [r for r in idx if r.get("widget_id") in wanted]
        else:
            selected = idx

        if not selected:
            return ToolResult.text("Error: no matching widgets found to export.", is_error=True)

        th = THEMES.get(theme, THEMES["editorial"])
        sections: list[str] = []
        for r in selected:
            sub = f'<p class="sub">{escape(r.get("subtitle", ""))}</p>' if r.get("subtitle") else ""
            sections.append(
                f'<section class="wcard">'
                f'<div class="whead"><h2>{escape(r["title"])}</h2>'
                f'<span class="badge">{escape(r["kind"])} · {escape(r["widget_id"])}</span></div>'
                f'{sub}<div class="wbody">{r["inner_html"]}</div></section>'
            )

        gallery_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:;" />
<title>{escape(gallery_title)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 28px; background: {th['bg']}; color: {th['ink']}; font-family: {FONT_STACK}; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; }}
  header.top {{ margin-bottom: 22px; }}
  header.top h1 {{ margin: 0; font-size: 24px; }}
  header.top p {{ margin: 6px 0 0; color: {th['muted']}; font-size: 13px; }}
  .wcard {{ background: {th['surface']}; border: 1px solid {th['border']}; border-radius: 14px; padding: 20px; margin-bottom: 20px; }}
  .whead {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; border-bottom: 1px solid {th['border']}; padding-bottom: 10px; margin-bottom: 14px; }}
  .whead h2 {{ margin: 0; font-size: 17px; }}
  .badge {{ font-size: 11px; padding: 3px 9px; border-radius: 999px; background: {th['layer_bg']}; color: {th['muted']}; }}
  .sub {{ margin: 0 0 12px; font-size: 13px; color: {th['muted']}; }}
  .wbody svg {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
</style>
</head>
<body>
  <main class="wrap">
    <header class="top">
      <h1>{escape(gallery_title)}</h1>
      <p>Exported {len(selected)} deterministic visual cards · Generated {_utc_now()} · Offline zero-CDN</p>
    </header>
    {''.join(sections)}
  </main>
</body>
</html>
"""
        g_bytes = gallery_html.encode("utf-8")
        g_sha = hashlib.sha256(g_bytes).hexdigest()
        slug = _slugify(gallery_title)
        rel = f"widgets/gallery_{slug}.html"
        await context.storage.awrite_bytes(rel, g_bytes)

        result = {
            "gallery_title": gallery_title,
            "widget_count": len(selected),
            "widget_ids": [r["widget_id"] for r in selected],
            "gallery_path": str(context.storage.path(rel)),
            "sha256": g_sha,
            "bytes": len(g_bytes),
        }
        return ToolResult.text(json.dumps(result, ensure_ascii=False, indent=2))

    async def widgets_command(self, context: CommandContext, args: str) -> CommandResult:
        async with self._locks[context.workspace_id]:
            idx = await context.storage.aread_json(INDEX_FILE, [])
        if not idx:
            return CommandResult.message("No visual widgets rendered yet in this workspace.")
        lines = [f"# Rendered Visual Widgets ({len(idx)})", ""]
        for r in idx[-15:]:
            lines.append(f"- `{r['widget_id']}` **[{r['kind']}]** {r['title']} (`{r['theme']}`, {r['bytes']} bytes)")
        return CommandResult.message("\n".join(lines))

    def register(self, context: PluginContext) -> None:
        context.register_extension(
            DOCTOR,
            DoctorSpec(
                "inline-widget-studio",
                lambda call: ["Inline Widget Studio SDK 1.2 plugin active (CJK-safe SVG + CSP-sanitized HTML cards)."],
            ),
        )
        context.register_prompt(
            PromptSpec(
                name="inline-widget-studio:policy",
                text=WIDGET_POLICY_PROMPT,
                priority=95,
            )
        )
        context.register_command(
            CommandSpec(
                name="widgets",
                handler=self.widgets_command,
                aliases=("gallery",),
                help_text="List rendered visual widgets in the current workspace.",
            )
        )
        context.register_tool(
            ToolSpec(
                name="widget_render_architecture",
                description=(
                    "Deterministically render a CJK-safe layered system architecture or workflow SVG diagram "
                    "plus standalone CSP-safe HTML preview card into workspace storage."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "subtitle": {"type": "string", "default": ""},
                        "theme": {"type": "string", "enum": ["editorial", "dark", "blueprint"], "default": "editorial"},
                        "nodes": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "label": {"type": "string"},
                                    "layer": {"type": "string"},
                                    "subtitle": {"type": "string"},
                                    "badge": {"type": "string"},
                                },
                                "required": ["id", "label"],
                            },
                        },
                        "edges": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "from": {"type": "string"},
                                    "to": {"type": "string"},
                                    "label": {"type": "string"},
                                    "style": {"type": "string", "enum": ["solid", "dashed"]},
                                },
                                "required": ["from", "to"],
                            },
                        },
                    },
                    "required": ["title", "nodes"],
                    "additionalProperties": False,
                },
                handler=self.render_architecture,
                enabled=True,
                tool_type="file",
                icon="🗺️",
            )
        )
        context.register_tool(
            ToolSpec(
                name="widget_render_chart",
                description=(
                    "Render publication-grade deterministic SVG charts (bar, grouped_bar, line, comparison_matrix) "
                    "with auto-scaled axes and CJK-safe typography into workspace storage."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "subtitle": {"type": "string", "default": ""},
                        "chart_type": {"type": "string", "enum": ["bar", "grouped_bar", "line", "comparison_matrix"], "default": "bar"},
                        "labels": {"type": "array", "items": {"type": "string"}},
                        "series": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "values": {"type": "array"},
                                },
                                "required": ["name", "values"],
                            },
                        },
                        "unit": {"type": "string", "default": ""},
                        "theme": {"type": "string", "enum": ["editorial", "dark", "blueprint"], "default": "editorial"},
                    },
                    "required": ["title", "labels", "series"],
                    "additionalProperties": False,
                },
                handler=self.render_chart,
                enabled=True,
                tool_type="file",
                icon="📈",
            )
        )
        context.register_tool(
            ToolSpec(
                name="widget_show_card",
                description=(
                    "Sanitize and persist an inline HTML/SVG visual card (strips <script>, inline JS handlers, "
                    "unsafe embeds, and javascript: URIs) as a standalone CSP-protected HTML artifact."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "subtitle": {"type": "string", "default": ""},
                        "widget_code": {"type": "string", "description": "HTML/SVG fragment to sanitize and wrap."},
                        "theme": {"type": "string", "enum": ["editorial", "dark", "blueprint"], "default": "editorial"},
                    },
                    "required": ["title", "widget_code"],
                    "additionalProperties": False,
                },
                handler=self.show_card,
                enabled=True,
                tool_type="file",
                icon="🎨",
            )
        )
        context.register_tool(
            ToolSpec(
                name="widget_export_gallery",
                description=(
                    "Combine all or selected workspace widgets into one offline, self-contained HTML report "
                    "gallery with a SHA-256 checksum."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "default": "Visual Widget Report Gallery"},
                        "theme": {"type": "string", "enum": ["editorial", "dark", "blueprint"], "default": "editorial"},
                        "widget_ids": {"type": "array", "items": {"type": "string"}},
                    },
                    "additionalProperties": False,
                },
                handler=self.export_gallery,
                enabled=True,
                tool_type="file",
                icon="🖼️",
            )
        )


plugin = InlineWidgetStudioPlugin()
