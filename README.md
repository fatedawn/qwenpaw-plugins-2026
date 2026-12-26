# QwenPaw Plugin & Agent Card Suite (`fatedawn`)

Production-ready, zero-external-dependency, zero-API-key plugins (QwenPaw SDK 1.2) and ModelScope AgentHub Agent Cards built by reusing verified open-source tools from [`fatedawn`](https://github.com/fatedawn).

All **6 / 6** entries (3 Plugin Track + 3 Agent Card Track) are officially live and submitted to the **QwenPaw Challenge 2026**!

## Track 2 · QwenPaw SDK 1.2 Plugins (`plugins/` & `dist/`)

All 3 plugins pass official `python -m qwenpaw.plugins.check <dir> --runtime` and full `PluginTestHost` integration tests:

1. **`crawlkit-reader`** (`dist/qwenpaw-crawlkit-reader-v1.0.0.zip`) — Multi-site intelligence collector, incremental SQLite deduplication, rank-delta tracker, cross-source resonance detector & CJK-aware HTML→Markdown extractor (45%+ token compression). Reuses `fatedawn/crawlkit` + `fatedawn/moon-readability`.
   - Marketplace: https://platform.agentscope.io/plugins/crawlkit-reader
   - Community Post: https://platform.agentscope.io/community/articles/7c9c8eca2c00b14fcdee6b7ce6db40dc
2. **`context-baton-handoff`** (`dist/qwenpaw-context-baton-handoff-v1.0.0.zip`) — Long-session context rollover & 55%–97% token saver with session FSM safety guard, 7-class secret redactor, anti-duplicate rotation guard & SHA-256 verified handoff packets. Ported from `fatedawn/context-baton`.
   - Marketplace: https://platform.agentscope.io/plugins/context-baton-handoff
   - Community Post: https://platform.agentscope.io/community/articles/0cc2619c072ba2808f35880ef6e85c3f
3. **`inline-widget-studio`** (`dist/qwenpaw-inline-widget-studio-v1.0.0.zip`) — Deterministic CJK-safe layered architecture SVG diagrams, publication-grade bar/line/comparison charts, CSP-sanitized HTML widget cards & single-file gallery export. Ported from `fatedawn/dsh-client-ui-show-widget` + `fatedawn/zhixing-b2b-mcp`.
   - Marketplace: https://platform.agentscope.io/plugins/inline-widget-studio
   - Community Post: https://platform.agentscope.io/community/articles/e2b0e57376538a108455fc464e244f72

## Track 1 · ModelScope QwenPaw Agent Cards (`agent-cards/`)

1. **`lean-financial-report-analyst`** (Brief #08 · Financial Statement Analysis) — Zero-mental-math deterministic `calc/` engine + multi-source threshold conflict detector (`xcheck.py`), reused from `fatedawn/ai-stock-research`.
   - AgentHub: https://www.modelscope.cn/agents/dragon43pp/lean-financial-report-analyst
   - Community Post: https://www.modelscope.cn/posts/441241
2. **`doc-share-privacy-guard`** (Brief #09 · Privacy Review for External Documents) — GB 11643-1999 ID + Luhn bank card + 7-class secret scanner, semantic consistent placeholders & two-pass zero-leak verification, inspired by `fatedawn/dsh-ops-skill`.
   - AgentHub: https://www.modelscope.cn/agents/dragon43pp/doc-share-privacy-guard
   - Community Post: https://www.modelscope.cn/posts/441243
3. **`tianji-storyboard-director`** (Custom topic · AI 漫剧/短视频分镜导演) — Seedance 2.0/2.5 / Kling / Veo storyboard prompt manual + deterministic 17-rule quality linter, reused from `fatedawn/ai-video-prompt-hub`.
   - AgentHub: https://www.modelscope.cn/agents/dragon43pp/tianji-storyboard-director
   - Community Post: https://www.modelscope.cn/posts/441248

## Verification

```bash
python -m pytest -v tests/
```

License: MIT (see [LICENSE](./LICENSE))
