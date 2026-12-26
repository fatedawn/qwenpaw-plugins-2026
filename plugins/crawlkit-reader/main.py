# -*- coding: utf-8 -*-
"""QwenPaw SDK 1.2 plugin: CrawlKit Reader & Multi-Source Intelligence Digest.

Combines:
- fatedawn/moon-readability CJK-aware HTML->Markdown noise stripping (45%+ token savings)
- fatedawn/crawlkit incremental SQLite ingestion, entity extraction, rank-delta diffing,
  cross-source resonance detection, and SHA-256 provenance digest export.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
import hashlib
import http.client
import ipaddress
import socket
import json
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

from qwenpaw.plugins import PluginContext
from qwenpaw.plugins.commands import CommandContext, CommandResult, CommandSpec
from qwenpaw.plugins.doctor import DOCTOR, DoctorSpec
from qwenpaw.plugins.tools import ToolContext, ToolResult, ToolSpec

from .intel_store import IntelStore, parse_feed_payload, utc_now
from .readability import extract_readable_markdown


DEFAULT_UA = "CrawlKitReader/1.0 (+https://github.com/fatedawn/crawlkit)"
MAX_FETCH_BYTES = 2 * 1024 * 1024  # 2 MiB hard safety cap


def _validate_http_url(url: str):
    parsed = urlsplit((url or "").strip())
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username is not None or parsed.password is not None):
        raise ValueError("Only public http:// or https:// URLs without credentials are supported")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Invalid URL port") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Invalid URL port")
    return parsed, port


def _public_address(host: str, port: int) -> str:
    addresses = {entry[4][0] for entry in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise ValueError("URL resolves to a non-public address")
    return sorted(addresses)[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self):
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self.address = address

    def connect(self):
        sock = socket.create_connection((self.address, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise


def _http_get_text(url: str, timeout: float = 15.0) -> str:
    current = url
    for _ in range(6):
        parsed, port = _validate_http_url(current)
        address = _public_address(parsed.hostname, port)
        cls = _PinnedHTTPSConnection if parsed.scheme == "https" else _PinnedHTTPConnection
        conn = cls(parsed.hostname, port, address, timeout)
        try:
            path = (parsed.path or "/") + ("?" + parsed.query if parsed.query else "")
            conn.request("GET", path, headers={"Host": parsed.netloc, "User-Agent": DEFAULT_UA, "Accept": "*/*"})
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                location = resp.getheader("Location")
                if not location:
                    raise ValueError("Redirect without Location")
                current = urljoin(current, location)
                continue
            if resp.status >= 400:
                raise ValueError(f"HTTP {resp.status}")
            data = resp.read(MAX_FETCH_BYTES + 1)
            if len(data) > MAX_FETCH_BYTES:
                data = data[:MAX_FETCH_BYTES]
            charset = resp.headers.get_content_charset() or "utf-8"
            return data.decode(charset, errors="replace")
        finally:
            conn.close()
    raise ValueError("Too many redirects")


class CrawlKitReaderPlugin:
    def __init__(self) -> None:
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def _db_path(self, context: ToolContext | CommandContext) -> Path:
        return context.storage.path("crawlkit_intel.sqlite")

    async def read_article(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        html = arguments.get("html") or ""
        url = (arguments.get("url") or "").strip()
        max_chars = int(arguments.get("max_chars", 16000))
        if not html and not url:
            return ToolResult.text("Error: provide either 'html' or 'url'.", is_error=True)

        source_mode = "inline_html"
        if not html and url:
            source_mode = "live_url"
            try:
                html = await asyncio.to_thread(_http_get_text, url, 15.0)
            except Exception as exc:
                return ToolResult.text(f"Error fetching URL {url}: {exc}", is_error=True)

        result = extract_readable_markdown(html, base_url=url, max_chars=max_chars)
        stats = result["stats"]
        context.logger.info(
            "crawlkit_read_article completed",
            fields={"mode": source_mode, "compression_pct": stats["token_compression_pct"]},
        )

        header_lines = [
            f"# {result['title'] or 'Untitled Article'}",
            "",
            f"- Source mode: `{source_mode}`" + (f" ({url})" if url else ""),
        ]
        if result.get("author"):
            header_lines.append(f"- Author: {result['author']}")
        if result.get("published_at"):
            header_lines.append(f"- Published: {result['published_at']}")
        header_lines.append(
            f"- Token compression: **{stats['raw_tokens_est']} -> {stats['clean_tokens_est']} tokens** "
            f"(**-{stats['token_compression_pct']}%**, bytes: {stats['raw_bytes']} -> {stats['clean_bytes']})"
        )
        header_lines.extend(["", "---", "", result["markdown"]])
        return ToolResult.text("\n".join(header_lines))

    async def ingest_feed(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        source = str(arguments.get("source") or "").strip()
        if not source:
            return ToolResult.text("Error: 'source' identifier is required.", is_error=True)

        items = arguments.get("items")
        raw_payload = arguments.get("raw_payload") or ""
        url = (arguments.get("url") or "").strip()
        fmt = str(arguments.get("format") or "auto")
        captured_at = arguments.get("captured_at")

        parsed_items: list[dict[str, Any]] = []
        if isinstance(items, list) and items:
            parsed_items = [x for x in items if isinstance(x, dict)]
        elif raw_payload:
            try:
                parsed_items = parse_feed_payload(raw_payload, fmt=fmt)
            except Exception as exc:
                return ToolResult.text(f"Error parsing raw_payload ({fmt}): {exc}", is_error=True)
        elif url:
            try:
                body = await asyncio.to_thread(_http_get_text, url, 15.0)
                parsed_items = parse_feed_payload(body, fmt=fmt)
            except Exception as exc:
                return ToolResult.text(f"Error fetching/parsing feed URL {url}: {exc}", is_error=True)
        else:
            return ToolResult.text(
                "Error: provide one of 'items' (list), 'raw_payload' (RSS/Atom/JSON text), or 'url'.",
                is_error=True,
            )

        db_path = self._db_path(context)
        async with self._locks[context.workspace_id]:
            summary = await asyncio.to_thread(self._ingest_sync, db_path, source, parsed_items, captured_at)

        context.logger.info("crawlkit_ingest_feed completed", fields=summary)
        return ToolResult.text(json.dumps(summary, ensure_ascii=False, indent=2))

    @staticmethod
    def _ingest_sync(db_path: Path, source: str, items: list[dict[str, Any]], captured_at: str | None) -> dict[str, Any]:
        with IntelStore(db_path) as store:
            return store.ingest(source, items, captured_at=captured_at)

    async def intel_brief(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        sources = arguments.get("sources")
        if isinstance(sources, str):
            sources = [s.strip() for s in sources.split(",") if s.strip()]
        query = str(arguments.get("query") or "")
        top_per_source = int(arguments.get("top_per_source", 8))
        include_deltas = bool(arguments.get("include_deltas", True))
        output_format = str(arguments.get("output_format") or "markdown").lower()

        db_path = self._db_path(context)
        async with self._locks[context.workspace_id]:
            brief, md = await asyncio.to_thread(
                self._brief_sync, db_path, sources, query, top_per_source, include_deltas
            )

        if output_format == "json":
            return ToolResult.text(json.dumps(brief, ensure_ascii=False, indent=2))
        return ToolResult.text(md)

    @staticmethod
    def _brief_sync(
        db_path: Path,
        sources: list[str] | None,
        query: str,
        top_per_source: int,
        include_deltas: bool,
    ) -> tuple[dict[str, Any], str]:
        with IntelStore(db_path) as store:
            brief = store.build_brief(
                sources=sources,
                query=query,
                top_per_source=top_per_source,
                include_deltas=include_deltas,
            )
            return brief, store.render_markdown_brief(brief)

    async def export_digest(self, context: ToolContext, arguments: dict[str, Any]) -> ToolResult:
        name = str(arguments.get("digest_name") or "daily-digest").strip()
        safe_name = "".join(c if (c.isalnum() or c in "-_") else "-" for c in name).strip("-") or "daily-digest"
        sources = arguments.get("sources")
        query = str(arguments.get("query") or "")
        top_per_source = int(arguments.get("top_per_source", 10))

        db_path = self._db_path(context)
        async with self._locks[context.workspace_id]:
            brief, md = await asyncio.to_thread(
                self._brief_sync, db_path, sources, query, top_per_source, True
            )

        md_bytes = md.encode("utf-8")
        json_bytes = json.dumps(brief, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
        md_sha = hashlib.sha256(md_bytes).hexdigest()
        json_sha = hashlib.sha256(json_bytes).hexdigest()

        md_rel = f"digests/{safe_name}.md"
        json_rel = f"digests/{safe_name}.json"
        manifest_rel = f"digests/{safe_name}.manifest.json"
        manifest = {
            "digest_name": safe_name,
            "exported_at": utc_now(),
            "sources": brief["sources"],
            "total_matched": brief["total_matched"],
            "markdown_file": md_rel,
            "markdown_sha256": md_sha,
            "json_file": json_rel,
            "json_sha256": json_sha,
        }
        await context.storage.awrite_bytes(md_rel, md_bytes)
        await context.storage.awrite_bytes(json_rel, json_bytes)
        await context.storage.awrite_json(manifest_rel, manifest)

        result = {
            **manifest,
            "markdown_path": str(context.storage.path(md_rel)),
            "json_path": str(context.storage.path(json_rel)),
        }
        return ToolResult.text(json.dumps(result, ensure_ascii=False, indent=2))

    async def intel_command(self, context: CommandContext, args: str) -> CommandResult:
        query = (args or "").strip()
        db_path = self._db_path(context)
        async with self._locks[context.workspace_id]:
            _, md = await asyncio.to_thread(self._brief_sync, db_path, None, query, 5, True)
        return CommandResult.message(md)

    def register(self, context: PluginContext) -> None:
        context.register_extension(
            DOCTOR,
            DoctorSpec(
                "crawlkit-reader",
                lambda call: ["CrawlKit Reader & Intel Digest SDK 1.2 plugin is active (zero external dependencies)."],
            ),
        )
        context.register_command(
            CommandSpec(
                name="intel",
                handler=self.intel_command,
                aliases=("brief",),
                help_text="Show latest multi-source intelligence briefing (optional keyword filter).",
            )
        )
        context.register_tool(
            ToolSpec(
                name="crawlkit_read_article",
                description=(
                    "Extract clean Markdown, title, author, and LLM token-compression metrics from raw HTML "
                    "or a live HTTP(S) URL using CJK-aware readability scoring (moon-readability algorithm)."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "html": {"type": "string", "description": "Raw HTML content to clean into Markdown."},
                        "url": {"type": "string", "description": "Live http(s) URL to fetch and clean (also used as base_url for relative links)."},
                        "max_chars": {"type": "integer", "minimum": 200, "maximum": 100000, "default": 16000},
                    },
                    "additionalProperties": False,
                },
                handler=self.read_article,
                enabled=True,
                tool_type="network",
                icon="📰",
            )
        )
        context.register_tool(
            ToolSpec(
                name="crawlkit_ingest_feed",
                description=(
                    "Ingest structured items, raw RSS/Atom/JSON feed text, or a live feed URL into persistent "
                    "workspace SQLite storage with incremental deduplication, entity extraction (GitHub repos, "
                    "domains, release tags), and snapshot rank tracking."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "source": {"type": "string", "description": "Logical source name (e.g. 'github-trending', 'hn-frontpage', 'zhihu-hot')."},
                        "items": {
                            "type": "array",
                            "description": "Structured feed items [{id?, title, url?, score?, rank?, summary?, author?, category?}].",
                            "items": {"type": "object"},
                        },
                        "raw_payload": {"type": "string", "description": "Raw RSS/Atom XML or JSON feed payload."},
                        "url": {"type": "string", "description": "Live RSS/Atom/JSON feed URL to fetch."},
                        "format": {"type": "string", "enum": ["auto", "json", "xml"], "default": "auto"},
                        "captured_at": {"type": "string", "description": "Optional ISO-8601 UTC timestamp for deterministic replays."},
                    },
                    "required": ["source"],
                    "additionalProperties": False,
                },
                handler=self.ingest_feed,
                enabled=True,
                tool_type="network",
                icon="🕷️",
            )
        )
        context.register_tool(
            ToolSpec(
                name="crawlkit_intel_brief",
                description=(
                    "Generate a multi-source intelligence briefing with snapshot rank-delta diffing "
                    "(new entries, rising, falling, dropped), cross-source resonance detection, "
                    "top extracted entities, and keyword filtering."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "sources": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional list of source names to include (omit for all).",
                        },
                        "query": {"type": "string", "default": "", "description": "Optional keyword filter across title/summary/category."},
                        "top_per_source": {"type": "integer", "minimum": 1, "maximum": 50, "default": 8},
                        "include_deltas": {"type": "boolean", "default": True},
                        "output_format": {"type": "string", "enum": ["markdown", "json"], "default": "markdown"},
                    },
                    "additionalProperties": False,
                },
                handler=self.intel_brief,
                enabled=True,
                tool_type="internal",
                icon="📊",
            )
        )
        context.register_tool(
            ToolSpec(
                name="crawlkit_export_digest",
                description=(
                    "Export the current multi-source intelligence briefing to Markdown + JSON files in "
                    "workspace storage alongside a SHA-256 provenance manifest."
                ),
                input_schema={
                    "type": "object",
                    "properties": {
                        "digest_name": {"type": "string", "default": "daily-digest"},
                        "sources": {"type": "array", "items": {"type": "string"}},
                        "query": {"type": "string", "default": ""},
                        "top_per_source": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
                    },
                    "additionalProperties": False,
                },
                handler=self.export_digest,
                enabled=True,
                tool_type="file",
                icon="📦",
            )
        )


plugin = CrawlKitReaderPlugin()
