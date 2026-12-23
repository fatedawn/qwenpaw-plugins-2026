# QwenPaw Plugin & Agent Card Suite (`fatedawn`)

Production-ready, zero-external-dependency, zero-API-key plugins (QwenPaw SDK 1.2) and ModelScope AgentHub Agent Cards built by reusing verified open-source tools from [`fatedawn`](https://github.com/fatedawn).

## Track 2 · QwenPaw SDK 1.2 Plugins (`plugins/` & `dist/`)

All 3 plugins pass official `python -m qwenpaw.plugins.check <dir> --runtime` and full `PluginTestHost` integration tests:

1. **`crawlkit-reader`** (`dist/qwenpaw-crawlkit-reader-v1.0.0.zip`) — Multi-site intelligence collector, incremental SQLite deduplication, rank-delta tracker, cross-source resonance detector & CJK-aware HTML→Markdown extractor (45%+ token compression). Reuses `fatedawn/crawlkit` + `fatedawn/moon-readability`.
2. **`context-baton-handoff`** (`dist/qwenpaw-context-baton-handoff-v1.0.0.zip`) — Long-session context rollover & 55%–97% token saver with session FSM safety guard, 7-class secret redactor, anti-duplicate rotation guard & SHA-256 verified handoff packets. Ported from `fatedawn/context-baton`.
3. **`inline-widget-studio`** (`dist/qwenpaw-inline-widget-studio-v1.0.0.zip`) — Deterministic CJK-safe layered architecture SVG diagrams, publication-grade bar/line/comparison charts, CSP-sanitized HTML widget cards & single-file gallery export. Ported from `fatedawn/dsh-client-ui-show-widget` + `fatedawn/zhixing-b2b-mcp`.

## Track 1 · ModelScope QwenPaw Agent Cards (`agent-cards/`)

1. **`lean-financial-report-analyst`** (Brief #08 · 财报分析) — Zero-mental-math deterministic `calc/` engine + multi-source threshold conflict detector (`xcheck.py`), reused from `fatedawn/ai-stock-research`.
2. **`doc-share-privacy-guard`** (Brief #09 · 文档对外分享前的隐私检查) — GB 11643-1999 ID + Luhn bank card + 7-class secret scanner, semantic consistent placeholders & two-pass zero-leak verification, inspired by `fatedawn/dsh-ops-skill`.
3. **`tianji-storyboard-director`** (Self-Defined · AI 漫剧/短视频分镜导演) — Seedance 2.0/2.5 / Kling / Veo storyboard prompt manual + deterministic 17-rule quality linter, reused from `fatedawn/ai-video-prompt-hub`.

## Verification

```bash
python -m pytest -v tests/
```

License: Apache-2.0
