# -*- coding: utf-8 -*-
"""End-to-end QwenPaw 2.3.1 PluginTestHost verification for all 3 Track 2 plugins.

Covers every single reproducible case (3 cases x 3 plugins = 9 core scenarios),
plus hot-reload and clean quiescent unload verification.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from qwenpaw.plugins.testing import PluginTestHost


PLUGINS_ROOT = Path(__file__).resolve().parent.parent / "plugins"


def _run(coro):
    return asyncio.run(coro)


def test_crawlkit_reader_all_three_cases(tmp_path: Path):
    async def scenario():
        plugin_dir = PLUGINS_ROOT / "crawlkit-reader"
        policy = {
            "crawlkit_read_article": "allow",
            "crawlkit_ingest_feed": "allow",
            "crawlkit_intel_brief": "allow",
            "crawlkit_export_digest": "allow",
        }
        async with PluginTestHost(tmp_path / "host_crawlkit", tool_policy=policy) as host:
            ctx = await host.load(plugin_dir)

            # Case 1: High-noise bilingual HTML -> clean Markdown + >45% token compression
            noisy_html = """<!doctype html>
            <html><head><title>QwenPaw SDK 1.2 实战指南 - 某技术博客</title>
            <meta name="author" content="Neil Li"/>
            <style>.nav{display:flex;color:red;} .ad-banner{height:400px;}</style>
            <script>window.__TRACKER__="SHOULD_NOT_APPEAR"; console.log("noise");</script>
            </head><body>
            <nav class="topbar"><a href="/a">首页</a><a href="/b">广告合作</a><a href="/c">登录</a><a href="/d">注册</a></nav>
            <aside class="sidebar-promo"><h3>猜你喜欢</h3><ul><li><a href="/ad1">限时特惠推广广告1</a></li><li><a href="/ad2">限时特惠推广广告2</a></li></ul></aside>
            <article class="post-content">
              <h1>QwenPaw SDK 1.2 实战指南</h1>
              <p>QwenPaw 2.3.1 引入了全新的公共插件 SDK 1.2，支持工作区隔离存储、工具治理与热重载，大幅提升多智能体系统稳定性。</p>
              <h2>性能实测对比</h2>
              <table>
                <tr><th>方案</th><th>吞吐量</th><th>压缩率</th></tr>
                <tr><td>moon-readability</td><td>1981 docs/s</td><td>45.0%</td></tr>
                <tr><td>jsdom</td><td>34 docs/s</td><td>0%</td></tr>
              </table>
              <pre><code class="language-python">from qwenpaw.plugins import PluginContext</code></pre>
            </article>
            <footer class="footer-copyright">Copyright 2026 Spam Footer All Rights Reserved</footer>
            </body></html>"""
            r1 = await host.call_tool("crawlkit_read_article", {"html": noisy_html, "url": "https://example.com/guide"})
            assert not r1.is_error
            txt1 = r1.content[0].text
            assert "QwenPaw SDK 1.2 实战指南" in txt1
            assert "某技术博客" not in txt1.splitlines()[0]
            assert "SHOULD_NOT_APPEAR" not in txt1
            assert "限时特惠推广广告" not in txt1
            assert "1981 docs/s" in txt1
            assert "```python" in txt1

            # Case 2: Dual-snapshot incremental ingest & rank-delta tracking
            snap1 = [
                {"id": "repo-a", "title": "agentscope-ai/QwenPaw v2.3.1 发布", "url": "https://github.com/agentscope-ai/QwenPaw", "score": 1200, "rank": 1},
                {"id": "repo-b", "title": "fatedawn/crawlkit 多站情报采集", "url": "https://github.com/fatedawn/crawlkit", "score": 800, "rank": 2},
                {"id": "repo-c", "title": "fatedawn/context-baton 长会话省流", "url": "https://github.com/fatedawn/context-baton", "score": 500, "rank": 3},
            ]
            snap2 = [
                {"id": "repo-c", "title": "fatedawn/context-baton 长会话省流", "url": "https://github.com/fatedawn/context-baton", "score": 1500, "rank": 1},
                {"id": "repo-a", "title": "agentscope-ai/QwenPaw v2.3.1 发布", "url": "https://github.com/agentscope-ai/QwenPaw", "score": 1300, "rank": 2},
                {"id": "repo-d", "title": "fatedawn/moon-readability 58x HTML 提取", "url": "https://github.com/fatedawn/moon-readability", "score": 900, "rank": 3},
            ]
            ing1 = json.loads((await host.call_tool("crawlkit_ingest_feed", {"source": "github-trending", "items": snap1, "captured_at": "2026-12-23T08:00:00Z"})).content[0].text)
            assert ing1["new_items"] == 3 and ing1["updated_items"] == 0
            ing2 = json.loads((await host.call_tool("crawlkit_ingest_feed", {"source": "github-trending", "items": snap2, "captured_at": "2026-12-23T09:00:00Z"})).content[0].text)
            assert ing2["new_items"] == 1 and ing2["updated_items"] == 2

            # Case 3: Cross-source resonance + SHA-256 digest export
            hn_rss = """<?xml version="1.0" encoding="UTF-8"?>
            <rss version="2.0"><channel><title>HN</title>
              <item><title>Show HN: agentscope-ai/QwenPaw Plugin SDK v2.3.1</title><link>https://github.com/agentscope-ai/QwenPaw</link><guid>hn-1</guid></item>
            </channel></rss>"""
            ing3 = json.loads((await host.call_tool("crawlkit_ingest_feed", {"source": "hn-frontpage", "raw_payload": hn_rss, "format": "xml"})).content[0].text)
            assert ing3["total_ingested"] == 1

            brief_json = json.loads((await host.call_tool("crawlkit_intel_brief", {"output_format": "json"})).content[0].text)
            delta = brief_json["deltas"]["github-trending"]
            assert delta["has_delta"] is True
            assert len(delta["new_entries"]) == 1 and delta["new_entries"][0]["item_id"] == "repo-d"
            assert len(delta["rising"]) == 1 and delta["rising"][0]["rank_delta"] == "+2"
            assert len(delta["falling"]) == 1 and delta["falling"][0]["rank_delta"] == "-1"
            assert len(delta["dropped"]) == 1 and delta["dropped"][0]["item_id"] == "repo-b"
            assert any("qwenpaw" in r["topic"].lower() for r in brief_json["cross_source_resonance"])

            exp = json.loads((await host.call_tool("crawlkit_export_digest", {"digest_name": "test-run"})).content[0].text)
            md_path = Path(exp["markdown_path"])
            assert md_path.exists()
            assert hashlib.sha256(md_path.read_bytes()).hexdigest() == exp["markdown_sha256"]

            assert (await host.reload(ctx.plugin_id)).ok
            report = await host.unload(ctx.plugin_id)
            assert report.clean and report.quiescent

    _run(scenario())


def test_context_baton_handoff_all_three_cases(tmp_path: Path):
    async def scenario():
        plugin_dir = PLUGINS_ROOT / "context-baton-handoff"
        policy = {
            "baton_inspect_budget": "allow",
            "baton_seal_checkpoint": "allow",
            "baton_verify_fidelity": "allow",
            "baton_resume_handoff": "allow",
        }
        async with PluginTestHost(tmp_path / "host_baton", tool_policy=policy) as host:
            ctx = await host.load(plugin_dir)

            # Case 1: FSM blocks PROCESSING, recommends ROLLOVER on IDLE
            r_busy = json.loads((await host.call_tool("baton_inspect_budget", {
                "transcript": "Running tests...\n• Thinking... (12s • esc to interrupt)",
                "current_context_tokens": 48000,
                "turns_remaining": 15,
            })).content[0].text)
            assert r_busy["recommendation"] == "WAIT_UNSAFE_STATE"
            assert r_busy["session_fsm"]["safe_to_rollover"] is False

            r_ready = json.loads((await host.call_tool("baton_inspect_budget", {
                "transcript": "All 106 tests passed.\n────────────────────\n❯ \n────────────────────",
                "current_context_tokens": 48000,
                "turns_remaining": 15,
                "target_handoff_tokens": 1100,
            })).content[0].text)
            assert r_ready["recommendation"] == "ROLLOVER_RECOMMENDED"
            assert r_ready["savings_estimate"]["reduction_pct"] == 97.7
            assert r_ready["savings_estimate"]["raw_saved_tokens"] == 703500

            # Case 2: Auto-redact secrets + anti-duplicate rotation guard
            fake_jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3OCJ9.abcdefghijkl123456"
            seal1 = json.loads((await host.call_tool("baton_seal_checkpoint", {
                "source_session_id": "sess-alpha-01",
                "goal": "Ship QwenPaw plugin SDK 1.2 migration without breaking storage.",
                "constraints": ["Zero third-party dependencies", "Never commit secrets"],
                "verified_decisions": ["All 3 plugins pass qwenpaw.plugins.check --runtime"],
                "modified_files": ["plugins/context-baton-handoff/main.py", "plugins/context-baton-handoff/baton_core.py"],
                "open_risks": [
                    f"Do not leak sk-demo1234567890abcdef or {fake_jwt}",
                    "DB URL postgres://admin:supersecret99@db.internal:5432/app",
                ],
                "next_step": "Run pytest and build release ZIP archives.",
                "before_context_tokens": 48000,
                "turns_remaining": 15,
            })).content[0].text)
            assert seal1["sealed"] is True
            assert seal1["redactions_applied"]["provider_api_key"] == 1
            assert seal1["redactions_applied"]["jwt_token"] == 1
            assert seal1["redactions_applied"]["url_credentials"] == 1
            handoff_md = Path(seal1["handoff_file"]).read_text(encoding="utf-8")
            assert "sk-demo1234567890abcdef" not in handoff_md
            assert "supersecret99" not in handoff_md
            assert fake_jwt not in handoff_md

            # Duplicate source session blocked by guard
            dup = await host.call_tool("baton_seal_checkpoint", {
                "source_session_id": "sess-alpha-01",
                "goal": "Duplicate attempt",
                "next_step": "Should block",
            })
            assert dup.is_error is True
            assert "duplicate_source_session" in dup.content[0].text

            # Case 3: Fidelity audit + Windows-safe single-line resume
            ver = json.loads((await host.call_tool("baton_verify_fidelity", {
                "baton_id": seal1["baton_id"],
                "required_constraints": ["Zero third-party dependencies", "Never commit secrets"],
                "required_files": ["plugins/context-baton-handoff/main.py"],
            })).content[0].text)
            assert ver["passed"] is True
            assert ver["fidelity_score_pct"] == 100.0
            assert ver["sha256_integrity_valid"] is True
            assert ver["secret_leaks_found"] == []

            res = json.loads((await host.call_tool("baton_resume_handoff", {
                "baton_id": seal1["baton_id"],
                "single_line_cli": True,
            })).content[0].text)
            assert res["windows_cmd_safe"] is True
            assert "\n" not in res["text"]
            assert "Ship QwenPaw plugin SDK 1.2 migration" in res["text"]

            assert (await host.reload(ctx.plugin_id)).ok
            report = await host.unload(ctx.plugin_id)
            assert report.clean and report.quiescent

    _run(scenario())


def test_inline_widget_studio_all_three_cases(tmp_path: Path):
    async def scenario():
        plugin_dir = PLUGINS_ROOT / "inline-widget-studio"
        policy = {
            "widget_render_architecture": "allow",
            "widget_render_chart": "allow",
            "widget_show_card": "allow",
            "widget_export_gallery": "allow",
        }
        async with PluginTestHost(tmp_path / "host_widget", tool_policy=policy) as host:
            ctx = await host.load(plugin_dir)

            # Case 1: Layered bilingual architecture SVG
            arch = json.loads((await host.call_tool("widget_render_architecture", {
                "title": "QwenPaw 多智能体插件架构",
                "subtitle": "零外链确定性 SVG 渲染示例",
                "theme": "blueprint",
                "nodes": [
                    {"id": "ui", "label": "对话入口 / Web Console", "layer": "接入层", "badge": "SDK 1.2"},
                    {"id": "orch", "label": "插件治理与路由", "layer": "编排层", "subtitle": "Tool Policy & Scope"},
                    {"id": "svg", "label": "确定性 SVG 渲染引擎", "layer": "编排层", "subtitle": "CJK 字宽精确排版"},
                    {"id": "store", "label": "工作区隔离存储", "layer": "存储层", "subtitle": "SQLite / Artifacts"},
                ],
                "edges": [
                    {"from": "ui", "to": "orch", "label": "ToolCall"},
                    {"from": "orch", "to": "svg", "label": "Schema 校验"},
                    {"from": "svg", "to": "store", "label": "落盘 SHA-256"},
                ],
            })).content[0].text)
            assert arch["layer_count"] == 3 and arch["node_count"] == 4 and arch["edge_count"] == 3
            svg_txt = Path(arch["svg_path"]).read_text(encoding="utf-8")
            assert svg_txt.startswith("<svg ") and "QwenPaw 多智能体插件架构" in svg_txt

            # Case 2: Grouped bar chart & comparison matrix SVG
            bar = json.loads((await host.call_tool("widget_render_chart", {
                "title": "HTML 正文提取吞吐量实测",
                "chart_type": "grouped_bar",
                "labels": ["Native", "JS", "Mozilla+jsdom"],
                "series": [{"name": "吞吐量", "values": [1981, 837, 34]}],
                "unit": " docs/s",
                "theme": "editorial",
            })).content[0].text)
            assert Path(bar["svg_path"]).exists()
            assert "1981 docs/s" in Path(bar["svg_path"]).read_text(encoding="utf-8")

            mat = json.loads((await host.call_tool("widget_render_chart", {
                "title": "三种上下文方案对比矩阵",
                "chart_type": "comparison_matrix",
                "labels": ["外部依赖", "Token 节省", "密钥脱敏"],
                "series": [
                    {"name": "Context Baton", "values": ["零依赖", "55%–97%", "自动 7 类"]},
                    {"name": "手工总结", "values": ["无", "不稳定", "易遗漏"]},
                ],
                "theme": "dark",
            })).content[0].text)
            assert Path(mat["svg_path"]).exists()

            # Case 3: XSS sanitization + single-file HTML gallery export
            card = json.loads((await host.call_tool("widget_show_card", {
                "title": "安全卡片测试",
                "widget_code": '<div onclick="steal()"><h3>安全汇总</h3><a href="javascript:alert(1)">link</a><script>alert(1)</script></div>',
            })).content[0].text)
            assert card["sanitization_removed"]["script_tags"] == 1
            assert card["sanitization_removed"]["inline_event_handlers"] == 1
            assert card["sanitization_removed"]["javascript_uris"] == 1
            card_html = Path(card["html_path"]).read_text(encoding="utf-8")
            assert "<script>" not in card_html
            assert "onclick=" not in card_html
            assert "Content-Security-Policy" in card_html

            gal = json.loads((await host.call_tool("widget_export_gallery", {
                "title": "QwenPaw 评测可视化总报告",
            })).content[0].text)
            assert gal["widget_count"] == 4
            gpath = Path(gal["gallery_path"])
            assert gpath.exists()
            assert hashlib.sha256(gpath.read_bytes()).hexdigest() == gal["sha256"]

            assert (await host.reload(ctx.plugin_id)).ok
            report = await host.unload(ctx.plugin_id)
            assert report.clean and report.quiescent

    _run(scenario())
