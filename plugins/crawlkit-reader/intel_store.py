# -*- coding: utf-8 -*-
"""Incremental SQLite intelligence store, entity extractor & rank-trend engine.

Ported from fatedawn/crawlkit (MIT) with zero third-party dependencies so
QwenPaw users can ingest feeds, deduplicate incrementally, track rank deltas,
detect cross-source resonance, and export SHA-256 provenance digests.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Any
from urllib.parse import urlparse
import xml.etree.ElementTree as ET


SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    source      TEXT NOT NULL,
    item_id     TEXT NOT NULL,
    title       TEXT NOT NULL,
    url         TEXT DEFAULT '',
    author      TEXT DEFAULT '',
    category    TEXT DEFAULT '',
    score       REAL DEFAULT 0,
    rank        INTEGER DEFAULT 0,
    summary     TEXT DEFAULT '',
    published   TEXT DEFAULT '',
    first_seen  TEXT NOT NULL,
    last_seen   TEXT NOT NULL,
    seen_count  INTEGER DEFAULT 1,
    PRIMARY KEY (source, item_id)
);

CREATE TABLE IF NOT EXISTS snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    item_count  INTEGER NOT NULL,
    payload_sha TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshot_ranks (
    snapshot_id INTEGER NOT NULL,
    source      TEXT NOT NULL,
    item_id     TEXT NOT NULL,
    title       TEXT NOT NULL,
    rank        INTEGER NOT NULL,
    score       REAL DEFAULT 0,
    PRIMARY KEY (snapshot_id, item_id)
);

CREATE TABLE IF NOT EXISTS entities (
    source      TEXT NOT NULL,
    kind        TEXT NOT NULL,
    value       TEXT NOT NULL,
    norm        TEXT NOT NULL,
    item_id     TEXT NOT NULL,
    seen_at     TEXT NOT NULL,
    PRIMARY KEY (source, kind, norm, item_id)
);

CREATE INDEX IF NOT EXISTS idx_items_source ON items (source, rank);
CREATE INDEX IF NOT EXISTS idx_entities_kind ON entities (kind, norm);
CREATE INDEX IF NOT EXISTS idx_snapshots_source ON snapshots (source, id);
"""

GH_REPO_RE = re.compile(r"(?:https?://github\.com/|(?<![A-Za-z0-9_./-]))([A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{2,64})")
GH_EXCLUDE_OWNERS = frozenset({
    "http", "https", "application", "text", "image", "audio", "video",
    "utf", "iso", "api", "v1", "v2", "v3", "en", "zh", "src", "docs", "bin",
})
URL_RE = re.compile(r"https?://[^\s<>\"'\]\)]+")
VERSION_RE = re.compile(r"\bv\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9._-]+)?\b")
TOKEN_NORM_RE = re.compile(r"[^\w\u4e00-\u9fff]+")


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stable_item_id(source: str, item: dict[str, Any], index: int) -> str:
    raw = str(item.get("id") or item.get("item_id") or item.get("url") or item.get("link") or item.get("title") or index)
    if len(raw) <= 64 and re.fullmatch(r"[A-Za-z0-9._:/-]+", raw):
        return raw
    return hashlib.sha256(f"{source}:{raw}".encode("utf-8")).hexdigest()[:16]


def parse_number(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        pass
    m = re.match(r"^([\d.]+)\s*([万亿wWkKmM])", s)
    if m:
        n = float(m.group(1))
        unit = m.group(2).lower()
        if unit == "亿":
            return n * 100_000_000.0
        if unit in ("万", "w"):
            return n * 10_000.0
        if unit == "k":
            return n * 1_000.0
        if unit == "m":
            return n * 1_000_000.0
    return 0.0


def extract_entities(text: str) -> list[tuple[str, str, str]]:
    """Extract normalized entities (github_repo, domain, version_tag) from text."""
    found: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()

    for m in URL_RE.finditer(text or ""):
        url = m.group(0).rstrip(".,;:!?")
        host = (urlparse(url).hostname or "").lower()
        if host and "." in host:
            key = ("domain", host)
            if key not in seen:
                seen.add(key)
                found.append(("domain", host, host))
        if "github.com/" in url.lower():
            parts = [p for p in urlparse(url).path.split("/") if p]
            if len(parts) >= 2 and parts[0].lower() not in ("topics", "orgs", "users", "search", "explore", "settings"):
                repo = f"{parts[0]}/{parts[1].removesuffix('.git')}"
                key = ("github_repo", repo.lower())
                if key not in seen:
                    seen.add(key)
                    found.append(("github_repo", repo, repo.lower()))

    for m in GH_REPO_RE.finditer(text or ""):
        repo = m.group(1).rstrip(".,;:!?)")
        owner = repo.split("/", 1)[0].lower()
        if owner in GH_EXCLUDE_OWNERS or owner.isdigit():
            continue
        if "/" in repo and "." not in owner:
            key = ("github_repo", repo.lower())
            if key not in seen:
                seen.add(key)
                found.append(("github_repo", repo, repo.lower()))

    for m in VERSION_RE.finditer(text or ""):
        ver = m.group(0)
        key = ("version_tag", ver.lower())
        if key not in seen:
            seen.add(key)
            found.append(("version_tag", ver, ver.lower()))

    return found


def parse_feed_payload(raw_text: str, fmt: str = "auto") -> list[dict[str, Any]]:
    """Parse RSS, Atom, Discourse JSON, GitHub Releases JSON, or generic JSON list."""
    text = (raw_text or "").strip()
    if not text:
        return []

    detected = fmt.lower().strip()
    if detected == "auto":
        detected = "json" if text.startswith(("{", "[")) else "xml"

    if detected == "json":
        obj = json.loads(text)
        if isinstance(obj, list):
            return [_normalize_json_item(x, idx + 1) for idx, x in enumerate(obj) if isinstance(x, dict)]
        if isinstance(obj, dict):
            # Discourse latest/top JSON
            topics = (obj.get("topic_list") or {}).get("topics")
            if isinstance(topics, list):
                return [_normalize_json_item(x, idx + 1) for idx, x in enumerate(topics) if isinstance(x, dict)]
            # Generic container keys
            for key in ("items", "hits", "entries", "data", "results", "records"):
                val = obj.get(key)
                if isinstance(val, list):
                    return [_normalize_json_item(x, idx + 1) for idx, x in enumerate(val) if isinstance(x, dict)]
        return []

    # XML: RSS 2.0 or Atom
    root = ET.fromstring(text)
    out: list[dict[str, Any]] = []
    # Strip namespaces for robust parsing
    def _strip(tag: str) -> str:
        return tag.split("}", 1)[-1].lower()

    entries = [el for el in root.iter() if _strip(el.tag) in ("item", "entry")]
    for idx, el in enumerate(entries, start=1):
        rec: dict[str, Any] = {"rank": idx}
        for child in el:
            ctag = _strip(child.tag)
            ctext = (child.text or "").strip()
            if ctag == "title" and ctext:
                rec["title"] = ctext
            elif ctag == "link":
                href = (child.attrib.get("href") or ctext or "").strip()
                if href and not rec.get("url"):
                    rec["url"] = href
            elif ctag in ("guid", "id") and ctext:
                rec["id"] = ctext
            elif ctag in ("description", "summary", "content") and ctext and not rec.get("summary"):
                rec["summary"] = re.sub(r"<[^>]+>", " ", ctext)[:600].strip()
            elif ctag in ("pubdate", "published", "updated") and ctext:
                rec["published"] = ctext
            elif ctag in ("author", "creator"):
                name = ctext or "".join(child.itertext()).strip()
                if name:
                    rec["author"] = name
        if rec.get("title"):
            out.append(rec)
    return out


def _normalize_json_item(x: dict[str, Any], default_rank: int) -> dict[str, Any]:
    title = str(x.get("title") or x.get("name") or x.get("headline") or "").strip()
    url = str(x.get("url") or x.get("html_url") or x.get("link") or x.get("slug") or "").strip()
    score = parse_number(
        x.get("score")
        or x.get("hot")
        or x.get("stars")
        or x.get("stargazers_count")
        or x.get("points")
        or x.get("views")
        or x.get("likes")
        or x.get("replies")
        or x.get("posts_count")
        or 0
    )
    rank = int(x.get("rank") or default_rank)
    summary = str(x.get("summary") or x.get("excerpt") or x.get("description") or x.get("body") or "")[:600].strip()
    author = str(x.get("author") or x.get("username") or x.get("owner") or "").strip()
    category = str(x.get("category") or x.get("cat") or x.get("language") or "").strip()
    published = str(x.get("published") or x.get("created_at") or x.get("published_at") or "").strip()
    item_id = str(x.get("id") or x.get("item_id") or "")
    return {
        "id": item_id,
        "title": title,
        "url": url,
        "author": author,
        "category": category,
        "score": score,
        "rank": rank,
        "summary": summary,
        "published": published,
    }


def _title_tokens(title: str) -> set[str]:
    clean = TOKEN_NORM_RE.sub(" ", (title or "").lower()).strip()
    tokens: set[str] = set()
    for part in clean.split():
        if len(part) >= 3 and re.fullmatch(r"[a-z0-9_]+", part):
            tokens.add(part)
        else:
            cjk = "".join(re.findall(r"[\u4e00-\u9fff]", part))
            for i in range(max(0, len(cjk) - 1)):
                tokens.add(cjk[i : i + 2])
    return tokens


class IntelStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.commit()
            self.conn.close()
        except Exception:
            pass

    def __enter__(self) -> "IntelStore":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def ingest(self, source: str, raw_items: list[dict[str, Any]], *, captured_at: str | None = None) -> dict[str, Any]:
        ts = captured_at or utc_now()
        norm_items: list[dict[str, Any]] = []
        for idx, raw in enumerate(raw_items, start=1):
            title = str(raw.get("title") or "").strip()
            if not title:
                continue
            iid = stable_item_id(source, raw, idx)
            norm_items.append({
                "item_id": iid,
                "title": title,
                "url": str(raw.get("url") or raw.get("link") or "").strip(),
                "author": str(raw.get("author") or "").strip(),
                "category": str(raw.get("category") or "").strip(),
                "score": parse_number(raw.get("score") or raw.get("hot") or raw.get("stars") or 0),
                "rank": int(raw.get("rank") or idx),
                "summary": str(raw.get("summary") or raw.get("body") or "")[:800].strip(),
                "published": str(raw.get("published") or raw.get("created_at") or "").strip(),
            })

        canon_bytes = json.dumps(norm_items, ensure_ascii=False, sort_keys=True).encode("utf-8")
        payload_sha = hashlib.sha256(canon_bytes).hexdigest()[:16]

        cur = self.conn.execute(
            "INSERT INTO snapshots (source, captured_at, item_count, payload_sha) VALUES (?,?,?,?)",
            (source, ts, len(norm_items), payload_sha),
        )
        snapshot_id = int(cur.lastrowid)

        new_count = 0
        updated_count = 0
        entity_count = 0

        for it in norm_items:
            existing = self.conn.execute(
                "SELECT seen_count FROM items WHERE source=? AND item_id=?",
                (source, it["item_id"]),
            ).fetchone()
            if existing:
                updated_count += 1
                self.conn.execute(
                    """UPDATE items SET
                        title=?, url=?, author=?, category=?, score=?, rank=?,
                        summary=?, published=?, last_seen=?, seen_count=seen_count+1
                       WHERE source=? AND item_id=?""",
                    (
                        it["title"], it["url"], it["author"], it["category"],
                        it["score"], it["rank"], it["summary"], it["published"],
                        ts, source, it["item_id"],
                    ),
                )
            else:
                new_count += 1
                self.conn.execute(
                    """INSERT INTO items
                       (source, item_id, title, url, author, category, score, rank, summary, published, first_seen, last_seen, seen_count)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1)""",
                    (
                        source, it["item_id"], it["title"], it["url"], it["author"],
                        it["category"], it["score"], it["rank"], it["summary"],
                        it["published"], ts, ts,
                    ),
                )

            self.conn.execute(
                """INSERT OR REPLACE INTO snapshot_ranks
                   (snapshot_id, source, item_id, title, rank, score)
                   VALUES (?,?,?,?,?,?)""",
                (snapshot_id, source, it["item_id"], it["title"], it["rank"], it["score"]),
            )

            blob = f"{it['title']} {it['url']} {it['summary']}"
            for kind, val, norm in extract_entities(blob):
                self.conn.execute(
                    """INSERT OR IGNORE INTO entities (source, kind, value, norm, item_id, seen_at)
                       VALUES (?,?,?,?,?,?)""",
                    (source, kind, val, norm, it["item_id"], ts),
                )
                entity_count += 1

        self.conn.commit()
        return {
            "source": source,
            "snapshot_id": snapshot_id,
            "captured_at": ts,
            "total_ingested": len(norm_items),
            "new_items": new_count,
            "updated_items": updated_count,
            "entities_extracted": entity_count,
            "payload_sha256_prefix": payload_sha,
        }

    def snapshot_delta(self, source: str) -> dict[str, Any]:
        snaps = self.conn.execute(
            "SELECT id, captured_at, item_count FROM snapshots WHERE source=? ORDER BY id DESC LIMIT 2",
            (source,),
        ).fetchall()
        if not snaps:
            return {"source": source, "has_delta": False, "reason": "no_snapshots"}
        latest = snaps[0]
        if len(snaps) < 2:
            return {
                "source": source,
                "has_delta": False,
                "reason": "only_one_snapshot",
                "latest_snapshot_id": latest["id"],
                "latest_captured_at": latest["captured_at"],
            }
        prev = snaps[1]
        cur_rows = {
            r["item_id"]: dict(r)
            for r in self.conn.execute("SELECT item_id, title, rank, score FROM snapshot_ranks WHERE snapshot_id=?", (latest["id"],))
        }
        prev_rows = {
            r["item_id"]: dict(r)
            for r in self.conn.execute("SELECT item_id, title, rank, score FROM snapshot_ranks WHERE snapshot_id=?", (prev["id"],))
        }

        new_entries: list[dict[str, Any]] = []
        rising: list[dict[str, Any]] = []
        falling: list[dict[str, Any]] = []
        dropped: list[dict[str, Any]] = []

        for iid, row in sorted(cur_rows.items(), key=lambda kv: kv[1]["rank"]):
            if iid not in prev_rows:
                new_entries.append({"item_id": iid, "title": row["title"], "rank": row["rank"], "score": row["score"]})
            else:
                delta = prev_rows[iid]["rank"] - row["rank"]  # positive = climbed up
                if delta > 0:
                    rising.append({
                        "item_id": iid, "title": row["title"],
                        "prev_rank": prev_rows[iid]["rank"], "rank": row["rank"],
                        "rank_delta": f"+{delta}", "score": row["score"],
                    })
                elif delta < 0:
                    falling.append({
                        "item_id": iid, "title": row["title"],
                        "prev_rank": prev_rows[iid]["rank"], "rank": row["rank"],
                        "rank_delta": str(delta), "score": row["score"],
                    })

        for iid, row in sorted(prev_rows.items(), key=lambda kv: kv[1]["rank"]):
            if iid not in cur_rows:
                dropped.append({"item_id": iid, "title": row["title"], "prev_rank": row["rank"]})

        rising.sort(key=lambda x: -int(x["rank_delta"]))
        return {
            "source": source,
            "has_delta": True,
            "prev_snapshot_id": prev["id"],
            "latest_snapshot_id": latest["id"],
            "new_entries": new_entries,
            "rising": rising,
            "falling": falling,
            "dropped": dropped,
        }

    def cross_source_resonance(self, *, min_sources: int = 2) -> list[dict[str, Any]]:
        """Detect topics/repos appearing across multiple distinct sources."""
        # 1. Exact shared GitHub repos across sources
        resonances: list[dict[str, Any]] = []
        repo_rows = self.conn.execute(
            """SELECT norm, MIN(value) AS display, COUNT(DISTINCT source) AS src_cnt,
                      GROUP_CONCAT(DISTINCT source) AS sources
               FROM entities WHERE kind='github_repo'
               GROUP BY norm HAVING src_cnt >= ? ORDER BY src_cnt DESC, norm ASC""",
            (min_sources,),
        ).fetchall()
        for r in repo_rows:
            resonances.append({
                "kind": "github_repo",
                "topic": r["display"],
                "source_count": r["src_cnt"],
                "sources": sorted((r["sources"] or "").split(",")),
            })

        # 2. Title token-overlap resonance across distinct sources
        all_items = [dict(r) for r in self.conn.execute("SELECT source, item_id, title, score FROM items ORDER BY score DESC LIMIT 300")]
        tok_cache = [(it, _title_tokens(it["title"])) for it in all_items]
        seen_pairs: set[tuple[str, str]] = set()
        for i in range(len(tok_cache)):
            it_a, ta = tok_cache[i]
            if len(ta) < 2:
                continue
            for j in range(i + 1, len(tok_cache)):
                it_b, tb = tok_cache[j]
                if it_a["source"] == it_b["source"] or len(tb) < 2:
                    continue
                inter = ta & tb
                jaccard = len(inter) / max(1, len(ta | tb))
                if len(inter) >= 2 and jaccard >= 0.30:
                    pair_key = tuple(sorted([f"{it_a['source']}:{it_a['item_id']}", f"{it_b['source']}:{it_b['item_id']}"]))
                    if pair_key not in seen_pairs:
                        seen_pairs.add(pair_key)
                        resonances.append({
                            "kind": "title_overlap",
                            "topic": it_a["title"],
                            "matched_title": it_b["title"],
                            "sources": sorted({it_a["source"], it_b["source"]}),
                            "source_count": 2,
                            "overlap_score": round(jaccard, 2),
                        })
        return resonances[:20]

    def build_brief(
        self,
        *,
        sources: list[str] | None = None,
        query: str = "",
        top_per_source: int = 8,
        include_deltas: bool = True,
    ) -> dict[str, Any]:
        if sources:
            placeholders = ",".join("?" for _ in sources)
            src_list = [
                r["source"]
                for r in self.conn.execute(
                    f"SELECT DISTINCT source FROM items WHERE source IN ({placeholders}) ORDER BY source",
                    sources,
                )
            ]
        else:
            src_list = [r["source"] for r in self.conn.execute("SELECT DISTINCT source FROM items ORDER BY source")]

        q = (query or "").strip().lower()
        by_source: dict[str, list[dict[str, Any]]] = {}
        deltas: dict[str, dict[str, Any]] = {}
        total_matched = 0

        for src in src_list:
            rows = [
                dict(r)
                for r in self.conn.execute(
                    "SELECT item_id, title, url, author, category, score, rank, summary, first_seen, last_seen, seen_count "
                    "FROM items WHERE source=? ORDER BY rank ASC, score DESC",
                    (src,),
                )
            ]
            if q:
                rows = [r for r in rows if q in (r["title"] + " " + r["summary"] + " " + r["category"]).lower()]
            total_matched += len(rows)
            by_source[src] = rows[:top_per_source]
            if include_deltas:
                deltas[src] = self.snapshot_delta(src)

        resonance = self.cross_source_resonance() if len(src_list) >= 2 else []
        top_entities = [
            dict(r)
            for r in self.conn.execute(
                """SELECT kind, MIN(value) AS value, COUNT(DISTINCT source) AS sources, COUNT(*) AS mentions
                   FROM entities GROUP BY kind, norm ORDER BY sources DESC, mentions DESC LIMIT 15"""
            )
        ]

        return {
            "generated_at": utc_now(),
            "sources": src_list,
            "query": query,
            "total_matched": total_matched,
            "by_source": by_source,
            "deltas": deltas,
            "cross_source_resonance": resonance,
            "top_entities": top_entities,
        }

    def render_markdown_brief(self, brief: dict[str, Any]) -> str:
        lines = [
            f"# Multi-Source Intelligence Brief ({brief['generated_at']})",
            "",
            f"- Sources: **{len(brief['sources'])}** ({', '.join(brief['sources']) or 'none'})",
            f"- Matched items: **{brief['total_matched']}**" + (f" (filter: `{brief['query']}`)" if brief.get("query") else ""),
            "",
        ]
        res = brief.get("cross_source_resonance") or []
        if res:
            lines.append("## Cross-Source Resonance")
            lines.append("")
            for r in res[:8]:
                srcs = " + ".join(r["sources"])
                lines.append(f"- **[{r['kind']}]** {r['topic']} (`{srcs}`)")
            lines.append("")

        for src in brief["sources"]:
            lines.append(f"## Source: `{src}`")
            lines.append("")
            d = (brief.get("deltas") or {}).get(src) or {}
            if d.get("has_delta"):
                lines.append(
                    f"> Snapshot delta (#{d['prev_snapshot_id']} -> #{d['latest_snapshot_id']}): "
                    f"**+{len(d['new_entries'])} new**, **{len(d['rising'])} rising**, "
                    f"**{len(d['falling'])} falling**, **{len(d['dropped'])} dropped**."
                )
                for r in d["rising"][:3]:
                    lines.append(f"> - Rising `{r['rank_delta']}`: #{r['prev_rank']} -> #{r['rank']} {r['title']}")
                for r in d["new_entries"][:3]:
                    lines.append(f"> - New entry #{r['rank']}: {r['title']}")
                lines.append("")

            rows = brief["by_source"].get(src) or []
            if not rows:
                lines.append("_No matching items._")
                lines.append("")
                continue
            lines.append("| Rank | Title | Score | Seen |")
            lines.append("| ---: | --- | ---: | ---: |")
            for r in rows:
                title = r["title"].replace("|", "\\|")
                cell = f"[{title}]({r['url']})" if r.get("url") else title
                score_str = f"{r['score']:.0f}" if r["score"] == int(r["score"]) else f"{r['score']:.1f}"
                lines.append(f"| {r['rank']} | {cell} | {score_str} | {r['seen_count']}x |")
            lines.append("")

        ents = brief.get("top_entities") or []
        if ents:
            lines.append("## Top Extracted Entities")
            lines.append("")
            lines.append("| Kind | Entity | Sources | Mentions |")
            lines.append("| --- | --- | ---: | ---: |")
            for e in ents[:10]:
                lines.append(f"| `{e['kind']}` | `{e['value']}` | {e['sources']} | {e['mentions']} |")
            lines.append("")

        return "\n".join(lines).strip() + "\n"
