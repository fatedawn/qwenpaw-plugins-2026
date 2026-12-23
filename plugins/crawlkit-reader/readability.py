# -*- coding: utf-8 -*-
"""CJK-aware HTML readability & Markdown extractor (ported from fatedawn/moon-readability).

Zero third-party dependencies — uses Python stdlib html.parser with DOM-tree
scoring, boilerplate stripping, site-suffix title cleanup, and accurate
CJK+Latin LLM token estimation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
import math
import re
from typing import Any
from urllib.parse import urljoin


DROP_TAGS = frozenset({
    "script", "style", "noscript", "template", "svg", "canvas", "iframe",
    "object", "embed", "form", "button", "input", "select", "textarea",
    "nav", "footer", "aside", "dialog", "menu", "menuitem",
})
VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
BLOCK_TAGS = frozenset({
    "article", "main", "section", "div", "p", "h1", "h2", "h3", "h4",
    "h5", "h6", "ul", "ol", "li", "blockquote", "pre", "table", "thead",
    "tbody", "tr", "figure", "figcaption", "header", "hr",
})
NEGATIVE_HINT_RE = re.compile(
    r"(?:^|[\s_\-])("
    r"nav|navbar|topbar|sidebar|side-bar|footer|foot|header|masthead|breadcrumb|"
    r"comment|comments|discuss|reply|replies|share|social|sponsor|promo|advert|"
    r"ads?|banner|cookie|popup|modal|subscribe|newsletter|related|recommend|"
    r"trending|popular|widget|toolbar|menu|pager|pagination|login|signup|toc|"
    r"copyright|disclaimer|qr|qrcode"
    r")(?:$|[\s_\-])",
    re.IGNORECASE,
)
POSITIVE_HINT_RE = re.compile(
    r"(?:^|[\s_\-])("
    r"article|post|entry|content|main|story|body|markdown|prose|rich[-_]?media|"
    r"detail|text|chapter|paper|doc|readme|blog"
    r")(?:$|[\s_\-])",
    re.IGNORECASE,
)
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
WORD_RE = re.compile(r"[A-Za-z0-9_]+")
MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
MULTI_NL_RE = re.compile(r"\n{3,}")
TITLE_SEP_RE = re.compile(r"\s+(?:[|\-–—·•]|::|»)\s+")


@dataclass
class _Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["_Node | str"] = field(default_factory=list)
    parent: "_Node | None" = None

    def attr_hint(self) -> str:
        return f"{self.attrs.get('id', '')} {self.attrs.get('class', '')} {self.attrs.get('role', '')}".strip()


class _DomBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("document")
        self.stack: list[_Node] = [self.root]
        self._skip_depth = 0
        self.title_text = ""
        self._in_title = False
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").lower().strip()
            val = attr_map.get("content", "").strip()
            if key and val and key not in self.meta:
                self.meta[key] = val
            return

        if t == "title":
            self._in_title = True
            return

        if self._skip_depth > 0:
            if t not in VOID_TAGS:
                self._skip_depth += 1
            return

        if t in DROP_TAGS or attr_map.get("aria-hidden", "").lower() == "true" or "hidden" in attr_map:
            if t not in VOID_TAGS:
                self._skip_depth = 1
            return

        style = attr_map.get("style", "").replace(" ", "").lower()
        if "display:none" in style or "visibility:hidden" in style:
            if t not in VOID_TAGS:
                self._skip_depth = 1
            return

        node = _Node(tag=t, attrs=attr_map, parent=self.stack[-1])
        self.stack[-1].children.append(node)
        if t not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
            return
        if self._skip_depth > 0:
            if t not in VOID_TAGS:
                self._skip_depth = max(0, self._skip_depth - 1)
            return
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == t:
                del self.stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_text += data
            return
        if self._skip_depth > 0 or not data:
            return
        self.stack[-1].children.append(data)


def estimate_tokens(text: str) -> int:
    """Estimate LLM tokens accurately for mixed CJK + Latin/code text."""
    if not text:
        return 0
    cjk_count = len(CJK_RE.findall(text))
    non_cjk = CJK_RE.sub(" ", text)
    words = len(WORD_RE.findall(non_cjk))
    punct = max(0, len(non_cjk.strip()) - sum(len(w) for w in WORD_RE.findall(non_cjk)) - non_cjk.count(" "))
    # CJK characters typically average ~0.7–0.9 tokens in modern BPE tokenizers; Latin words ~1.3 tokens
    return max(1, int(math.ceil(cjk_count * 0.85 + words * 1.25 + punct * 0.35)))


def clean_title(raw_title: str, og_title: str = "", h1_text: str = "") -> str:
    """Clean document title by stripping trailing site suffixes while preserving meaning."""
    candidate = (og_title or raw_title or h1_text or "").strip()
    candidate = MULTI_SPACE_RE.sub(" ", candidate)
    if not candidate:
        return ""
    parts = TITLE_SEP_RE.split(candidate)
    if len(parts) >= 2:
        # Prefer the longest informative segment unless the first segment is clearly the headline
        first = parts[0].strip()
        if len(first) >= 8 and len(first) >= len(parts[-1].strip()):
            return first
        return max(parts, key=lambda s: len(s.strip())).strip()
    return candidate


def _collect_text(node: _Node, *, skip_links: bool = False) -> str:
    parts: list[str] = []
    for ch in node.children:
        if isinstance(ch, str):
            parts.append(ch)
        else:
            if skip_links and ch.tag == "a":
                continue
            parts.append(_collect_text(ch, skip_links=skip_links))
    return MULTI_SPACE_RE.sub(" ", "".join(parts)).strip()


def _link_density(node: _Node) -> float:
    total_text = _collect_text(node)
    if not total_text:
        return 1.0
    non_link = _collect_text(node, skip_links=True)
    link_chars = max(0, len(total_text) - len(non_link))
    return min(1.0, link_chars / max(1, len(total_text)))


def _score_node(node: _Node) -> float:
    if node.tag not in ("article", "main", "section", "div", "body", "document"):
        return -1e9
    hint = node.attr_hint()
    if hint and NEGATIVE_HINT_RE.search(hint) and not POSITIVE_HINT_RE.search(hint):
        return -50.0

    text = _collect_text(node)
    if len(text) < 40:
        return -20.0

    score = 0.0
    if node.tag == "article":
        score += 38.0
    elif node.tag == "main":
        score += 34.0
    elif node.tag == "section":
        score += 12.0
    elif node.tag == "div":
        score += 6.0

    if hint and POSITIVE_HINT_RE.search(hint):
        score += 26.0
    if hint and NEGATIVE_HINT_RE.search(hint):
        score -= 30.0

    # Paragraph & punctuation richness (CJK + Latin)
    p_count = 0
    heading_count = 0
    code_count = 0
    for ch in node.children:
        if isinstance(ch, _Node):
            if ch.tag == "p":
                p_text = _collect_text(ch)
                if len(p_text) >= 20:
                    p_count += 1
                    score += min(18.0, len(p_text) / 35.0)
            elif ch.tag in ("h1", "h2", "h3"):
                heading_count += 1
            elif ch.tag in ("pre", "code", "table", "blockquote"):
                code_count += 1

    commas = text.count(",") + text.count("，") + text.count("。") + text.count(".") + text.count("、")
    score += min(45.0, commas * 1.4)
    score += min(35.0, math.sqrt(len(text)) * 1.6)
    score += p_count * 4.5 + min(3, heading_count) * 4.0 + min(4, code_count) * 5.0

    ld = _link_density(node)
    score *= max(0.15, 1.0 - ld * 1.15)
    return score


def _select_best_container(root: _Node) -> _Node:
    best = root
    best_score = -1e9

    def walk(node: _Node) -> None:
        nonlocal best, best_score
        if node.tag in ("article", "main", "section", "div", "body"):
            s = _score_node(node)
            if s > best_score:
                best_score = s
                best = node
        for ch in node.children:
            if isinstance(ch, _Node):
                walk(ch)

    walk(root)
    return best


def _is_noise_subtree(node: _Node) -> bool:
    if node.tag in DROP_TAGS:
        return True
    hint = node.attr_hint()
    if hint and NEGATIVE_HINT_RE.search(hint) and not POSITIVE_HINT_RE.search(hint):
        text = _collect_text(node)
        if len(text) < 400 or _link_density(node) > 0.35:
            return True
    if node.tag in ("div", "section", "ul", "ol") and _link_density(node) > 0.72 and len(_collect_text(node)) < 600:
        return True
    return False


def _render_inline(node: _Node, base_url: str = "") -> str:
    parts: list[str] = []
    for ch in node.children:
        if isinstance(ch, str):
            parts.append(MULTI_SPACE_RE.sub(" ", ch))
        elif ch.tag == "br":
            parts.append("\n")
        elif ch.tag in ("strong", "b"):
            t = _render_inline(ch, base_url).strip()
            if t:
                parts.append(f"**{t}**")
        elif ch.tag in ("em", "i"):
            t = _render_inline(ch, base_url).strip()
            if t:
                parts.append(f"*{t}*")
        elif ch.tag == "code":
            t = _collect_text(ch)
            if t:
                parts.append(f"`{t}`")
        elif ch.tag == "a":
            label = _render_inline(ch, base_url).strip()
            href = ch.attrs.get("href", "").strip()
            if href and not href.lower().startswith(("javascript:", "mailto:", "#")):
                if base_url:
                    href = urljoin(base_url, href)
                if label and label != href:
                    parts.append(f"[{label}]({href})")
                elif label:
                    parts.append(label)
            elif label:
                parts.append(label)
        elif ch.tag == "img":
            alt = ch.attrs.get("alt", "").strip()
            if alt:
                parts.append(f"[Image: {alt}]")
        else:
            parts.append(_render_inline(ch, base_url))
    return "".join(parts)


def _render_table(node: _Node, base_url: str = "") -> str:
    rows: list[list[str]] = []

    def collect_rows(n: _Node) -> None:
        for ch in n.children:
            if isinstance(ch, _Node):
                if ch.tag == "tr":
                    cells = []
                    for c in ch.children:
                        if isinstance(c, _Node) and c.tag in ("th", "td"):
                            cells.append(_render_inline(c, base_url).strip().replace("|", "\\|").replace("\n", " "))
                    if cells:
                        rows.append(cells)
                else:
                    collect_rows(ch)

    collect_rows(node)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    norm = [r + [""] * (width - len(r)) for r in rows]
    out = [
        "| " + " | ".join(norm[0]) + " |",
        "| " + " | ".join(["---"] * width) + " |",
    ]
    for r in norm[1:]:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


def _render_blocks(node: _Node, base_url: str = "", depth: int = 0) -> list[str]:
    out: list[str] = []
    inline_buf: list[str] = []

    def flush_inline() -> None:
        if inline_buf:
            txt = MULTI_SPACE_RE.sub(" ", "".join(inline_buf)).strip()
            if txt:
                out.append(txt)
            inline_buf.clear()

    for ch in node.children:
        if isinstance(ch, str):
            if ch.strip():
                inline_buf.append(ch)
            continue
        if _is_noise_subtree(ch):
            continue

        t = ch.tag
        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            flush_inline()
            level = int(t[1])
            txt = _render_inline(ch, base_url).strip()
            if txt:
                out.append(f"{'#' * level} {txt}")
        elif t == "p":
            flush_inline()
            txt = _render_inline(ch, base_url).strip()
            if txt:
                out.append(txt)
        elif t == "pre":
            flush_inline()
            raw_code = "".join(_raw_text(ch)).strip("\n")
            if raw_code:
                lang = ""
                for sub in ch.children:
                    if isinstance(sub, _Node) and sub.tag == "code":
                        cls = sub.attrs.get("class", "")
                        m = re.search(r"(?:language-|lang-)([A-Za-z0-9_+-]+)", cls)
                        if m:
                            lang = m.group(1)
                out.append(f"```{lang}\n{raw_code}\n```")
        elif t == "blockquote":
            flush_inline()
            sub_blocks = _render_blocks(ch, base_url, depth + 1)
            if sub_blocks:
                quoted = "\n".join(f"> {ln}" for b in sub_blocks for ln in b.splitlines())
                out.append(quoted)
        elif t in ("ul", "ol"):
            flush_inline()
            idx = 1
            li_lines: list[str] = []
            for sub in ch.children:
                if isinstance(sub, _Node) and sub.tag == "li":
                    txt = _render_inline(sub, base_url).strip()
                    if txt:
                        prefix = f"{idx}. " if t == "ol" else "- "
                        li_lines.append(f"{prefix}{txt}")
                        idx += 1
            if li_lines:
                out.append("\n".join(li_lines))
        elif t == "table":
            flush_inline()
            tbl = _render_table(ch, base_url)
            if tbl:
                out.append(tbl)
        elif t == "hr":
            flush_inline()
            out.append("---")
        elif t in BLOCK_TAGS:
            flush_inline()
            out.extend(_render_blocks(ch, base_url, depth + 1))
        else:
            inline_buf.append(_render_inline(ch, base_url))

    flush_inline()
    return out


def _raw_text(node: _Node) -> list[str]:
    parts: list[str] = []
    for ch in node.children:
        if isinstance(ch, str):
            parts.append(ch)
        elif ch.tag == "br":
            parts.append("\n")
        else:
            parts.extend(_raw_text(ch))
    return parts


def _find_first_h1(node: _Node) -> str:
    for ch in node.children:
        if isinstance(ch, _Node):
            if ch.tag == "h1":
                t = _collect_text(ch)
                if t:
                    return t
            found = _find_first_h1(ch)
            if found:
                return found
    return ""


def extract_readable_markdown(html: str, *, base_url: str = "", max_chars: int = 16000) -> dict[str, Any]:
    """Extract clean Markdown + metadata + token-compression metrics from HTML."""
    builder = _DomBuilder()
    builder.feed(html or "")
    builder.close()

    best = _select_best_container(builder.root)
    h1_text = _find_first_h1(best) or _find_first_h1(builder.root)
    title = clean_title(
        builder.title_text,
        og_title=builder.meta.get("og:title", ""),
        h1_text=h1_text,
    )
    author = builder.meta.get("author") or builder.meta.get("article:author") or ""
    description = builder.meta.get("description") or builder.meta.get("og:description") or ""
    published_at = (
        builder.meta.get("article:published_time")
        or builder.meta.get("pubdate")
        or builder.meta.get("date")
        or ""
    )

    blocks = _render_blocks(best, base_url=base_url)
    markdown = MULTI_NL_RE.sub("\n\n", "\n\n".join(blocks)).strip()

    # Fallback to root if best container was overly narrow
    if len(markdown) < 40 and best is not builder.root:
        blocks = _render_blocks(builder.root, base_url=base_url)
        markdown = MULTI_NL_RE.sub("\n\n", "\n\n".join(blocks)).strip()

    truncated = False
    if max_chars > 0 and len(markdown) > max_chars:
        markdown = markdown[:max_chars].rstrip() + "\n\n...(truncated)"
        truncated = True

    raw_bytes = len((html or "").encode("utf-8"))
    clean_bytes = len(markdown.encode("utf-8"))
    raw_tokens = estimate_tokens(html or "")
    clean_tokens = estimate_tokens(markdown)
    compression_pct = round((1.0 - clean_tokens / max(1, raw_tokens)) * 100.0, 1)

    return {
        "title": title,
        "author": author,
        "published_at": published_at,
        "description": description,
        "base_url": base_url,
        "markdown": markdown,
        "truncated": truncated,
        "stats": {
            "raw_bytes": raw_bytes,
            "clean_bytes": clean_bytes,
            "raw_tokens_est": raw_tokens,
            "clean_tokens_est": clean_tokens,
            "token_compression_pct": compression_pct,
            "byte_compression_pct": round((1.0 - clean_bytes / max(1, raw_bytes)) * 100.0, 1),
        },
    }
