# -*- coding: utf-8 -*-
"""Deterministic CJK-safe SVG architecture diagrams, charts & sanitized HTML widgets.

Zero third-party dependencies, zero external CDN links, exact CJK glyph-width
calculation to eliminate overlapping/clipped labels.
"""
from __future__ import annotations

from collections import defaultdict
from html import escape
import math
import re
from typing import Any


THEMES: dict[str, dict[str, Any]] = {
    "editorial": {
        "bg": "#FAF9F6",
        "surface": "#FFFFFF",
        "layer_bg": "#F1F5F9",
        "border": "#CBD5E1",
        "ink": "#0F172A",
        "muted": "#475569",
        "grid": "#E2E8F0",
        "palette": ["#2563EB", "#0D9488", "#D97706", "#7C3AED", "#DC2626", "#059669"],
    },
    "dark": {
        "bg": "#0B1120",
        "surface": "#111827",
        "layer_bg": "#1E293B",
        "border": "#334155",
        "ink": "#F8FAFC",
        "muted": "#94A3B8",
        "grid": "#1F2937",
        "palette": ["#38BDF8", "#34D399", "#FBBF24", "#A78BFA", "#FB7185", "#2DD4BF"],
    },
    "blueprint": {
        "bg": "#F0F6FF",
        "surface": "#FFFFFF",
        "layer_bg": "#E0EEFF",
        "border": "#93C5FD",
        "ink": "#1E3A8A",
        "muted": "#3B5998",
        "grid": "#DBEAFE",
        "palette": ["#1D4ED8", "#0284C7", "#0F766E", "#4338CA", "#B45309", "#15803D"],
    },
}

FONT_STACK = "'PingFang SC', 'Microsoft YaHei', 'Noto Sans CJK SC', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif"

SCRIPT_TAG_RE = re.compile(r"<\s*script\b[^>]*>[\s\S]*?<\s*/\s*script\s*>", re.IGNORECASE)
IFRAME_TAG_RE = re.compile(r"<\s*(?:iframe|object|embed|form)\b[^>]*>[\s\S]*?<\s*/\s*(?:iframe|object|embed|form)\s*>", re.IGNORECASE)
INLINE_EVENT_RE = re.compile(r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
JS_URI_RE = re.compile(r"(href|src|xlink:href)\s*=\s*([\"'])\s*javascript:[^\"']*\2", re.IGNORECASE)


def visual_text_width(text: str, font_size: float = 14.0) -> float:
    """Estimate rendered pixel width accurately for mixed CJK + ASCII text."""
    w = 0.0
    for ch in text or "":
        code = ord(ch)
        if code > 0x2E7F:  # CJK / full-width symbols
            w += font_size * 1.02
        elif ch.isupper():
            w += font_size * 0.68
        elif ch in "ilI1.,|:;! ":
            w += font_size * 0.34
        else:
            w += font_size * 0.56
    return w


def truncate_label(text: str, max_px: float, font_size: float = 13.0) -> str:
    s = str(text or "").strip()
    if visual_text_width(s, font_size) <= max_px:
        return s
    out: list[str] = []
    acc = 0.0
    ell = font_size * 0.9
    for ch in s:
        cw = visual_text_width(ch, font_size)
        if acc + cw + ell > max_px:
            break
        out.append(ch)
        acc += cw
    return "".join(out).rstrip() + "…"


def sanitize_widget_html(fragment: str) -> tuple[str, dict[str, int]]:
    """Strip unsafe scripts, embedded frames, inline JS handlers, and javascript: URIs."""
    text = fragment or ""
    removed: dict[str, int] = {}
    for key, pat, repl in (
        ("script_tags", SCRIPT_TAG_RE, ""),
        ("unsafe_embeds", IFRAME_TAG_RE, ""),
        ("inline_event_handlers", INLINE_EVENT_RE, ""),
        ("javascript_uris", JS_URI_RE, r'\1="#"'),
    ):
        text, n = pat.subn(repl, text)
        if n:
            removed[key] = n
    return text.strip(), removed


def wrap_standalone_html(title: str, inner_html: str, *, theme_name: str = "editorial", subtitle: str = "") -> str:
    th = THEMES.get(theme_name, THEMES["editorial"])
    sub_block = f'<p class="sub">{escape(subtitle)}</p>' if subtitle else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:;" />
<title>{escape(title)}</title>
<style>
  :root {{ color-scheme: {'dark' if theme_name == 'dark' else 'light'}; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 24px;
    background: {th['bg']}; color: {th['ink']};
    font-family: {FONT_STACK}; line-height: 1.55;
  }}
  .card {{
    max-width: 1080px; margin: 0 auto;
    background: {th['surface']}; border: 1px solid {th['border']};
    border-radius: 14px; padding: 20px 24px;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.06);
  }}
  .card-head {{ margin-bottom: 14px; border-bottom: 1px solid {th['border']}; padding-bottom: 10px; }}
  .card-head h1 {{ margin: 0; font-size: 18px; font-weight: 700; letter-spacing: -0.01em; }}
  .card-head .sub {{ margin: 4px 0 0; font-size: 13px; color: {th['muted']}; }}
  .card-body svg {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ border: 1px solid {th['border']}; padding: 8px 10px; text-align: left; }}
  th {{ background: {th['layer_bg']}; font-weight: 600; }}
</style>
</head>
<body>
  <article class="card">
    <header class="card-head">
      <h1>{escape(title)}</h1>
      {sub_block}
    </header>
    <section class="card-body">
      {inner_html}
    </section>
  </article>
</body>
</html>
"""


def render_architecture_svg(
    *,
    title: str,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]] | None = None,
    theme_name: str = "editorial",
    subtitle: str = "",
) -> dict[str, Any]:
    """Deterministically lay out layered architecture nodes + directed edges into crisp SVG."""
    th = THEMES.get(theme_name, THEMES["editorial"])
    palette = th["palette"]
    edges = edges or []

    # Group nodes by layer in insertion order
    layer_order: list[str] = []
    by_layer: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for idx, n in enumerate(nodes):
        nid = str(n.get("id") or f"n{idx + 1}")
        layer = str(n.get("layer") or "Core Layer")
        if layer not in by_layer:
            layer_order.append(layer)
        by_layer[layer].append({
            "id": nid,
            "label": str(n.get("label") or nid),
            "subtitle": str(n.get("subtitle") or ""),
            "badge": str(n.get("badge") or ""),
            "layer": layer,
        })

    pad_x = 36
    header_h = 74 if subtitle else 54
    layer_pad_x = 20
    layer_pad_top = 34
    layer_pad_bottom = 18
    layer_gap_y = 26
    node_gap_x = 22
    node_h = 66

    # Compute node widths based on CJK-aware text width
    node_widths: dict[str, float] = {}
    layer_widths: list[float] = []
    for layer in layer_order:
        row = by_layer[layer]
        total_w = layer_pad_x * 2 + node_gap_x * max(0, len(row) - 1)
        for n in row:
            w_main = visual_text_width(n["label"], 14.0) + 34
            w_sub = visual_text_width(n["subtitle"], 11.5) + 30 if n["subtitle"] else 0.0
            w_badge = visual_text_width(n["badge"], 10.0) + 28 if n["badge"] else 0.0
            nw = max(145.0, min(280.0, max(w_main, w_sub, w_badge)))
            node_widths[n["id"]] = nw
            total_w += nw
        layer_widths.append(total_w)

    inner_w = max(720.0, max(layer_widths) if layer_widths else 720.0)
    canvas_w = int(math.ceil(inner_w + pad_x * 2))

    # Position layers and nodes
    coords: dict[str, tuple[float, float, float, float, str]] = {}
    layer_boxes: list[tuple[str, float, float, float, float, str]] = []
    cur_y = float(header_h)
    for l_idx, layer in enumerate(layer_order):
        accent = palette[l_idx % len(palette)]
        row = by_layer[layer]
        box_h = layer_pad_top + node_h + layer_pad_bottom
        layer_boxes.append((layer, float(pad_x), cur_y, inner_w, float(box_h), accent))

        row_content_w = sum(node_widths[n["id"]] for n in row) + node_gap_x * max(0, len(row) - 1)
        cur_x = pad_x + (inner_w - row_content_w) / 2.0
        ny = cur_y + layer_pad_top
        for n in row:
            nw = node_widths[n["id"]]
            coords[n["id"]] = (cur_x, ny, nw, float(node_h), accent)
            cur_x += nw + node_gap_x
        cur_y += box_h + layer_gap_y

    canvas_h = int(math.ceil(cur_y + 18))

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {canvas_w} {canvas_h}" '
        f'width="{canvas_w}" height="{canvas_h}" role="img" aria-label="{escape(title)}">',
        "<defs>",
        f'  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{th["muted"]}"/></marker>',
        "</defs>",
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" rx="12" fill="{th["bg"]}"/>',
        f'<text x="{pad_x}" y="32" font-family="{FONT_STACK}" font-size="19" font-weight="700" fill="{th["ink"]}">{escape(title)}</text>',
    ]
    if subtitle:
        svg.append(
            f'<text x="{pad_x}" y="53" font-family="{FONT_STACK}" font-size="12.5" fill="{th["muted"]}">{escape(subtitle)}</text>'
        )

    # Layer containers
    for layer, lx, ly, lw, lh, accent in layer_boxes:
        svg.append(
            f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" rx="10" '
            f'fill="{th["layer_bg"]}" stroke="{th["border"]}" stroke-width="1"/>'
        )
        svg.append(
            f'<rect x="{lx:.1f}" y="{ly:.1f}" width="5" height="{lh:.1f}" rx="2" fill="{accent}"/>'
        )
        svg.append(
            f'<text x="{lx + 16:.1f}" y="{ly + 22:.1f}" font-family="{FONT_STACK}" font-size="12.5" '
            f'font-weight="700" fill="{accent}">{escape(layer)}</text>'
        )

    # Edges (drawn behind nodes? Draw cleanly between edge ports after layers)
    drawn_edges = 0
    for e in edges:
        src = str(e.get("from") or e.get("source") or "")
        dst = str(e.get("to") or e.get("target") or "")
        if src not in coords or dst not in coords:
            continue
        sx, sy, sw, sh, _ = coords[src]
        dx, dy, dw, dh, _ = coords[dst]
        label = str(e.get("label") or "").strip()
        dashed = ' stroke-dasharray="5,4"' if str(e.get("style") or "") == "dashed" else ""

        if abs(sy - dy) < 5:  # same layer horizontal
            if sx < dx:
                x1, y1, x2, y2 = sx + sw, sy + sh / 2, dx - 3, dy + dh / 2
            else:
                x1, y1, x2, y2 = sx, sy + sh / 2, dx + dw + 3, dy + dh / 2
            path_d = f"M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"
            mx, my = (x1 + x2) / 2, y1 - 8
        else:  # vertical / cross-layer cubic bezier
            if sy < dy:
                x1, y1, x2, y2 = sx + sw / 2, sy + sh, dx + dw / 2, dy - 3
            else:
                x1, y1, x2, y2 = sx + sw / 2, sy, dx + dw / 2, dy + dh + 3
            cy = (y1 + y2) / 2
            path_d = f"M {x1:.1f} {y1:.1f} C {x1:.1f} {cy:.1f}, {x2:.1f} {cy:.1f}, {x2:.1f} {y2:.1f}"
            mx, my = (x1 + x2) / 2, cy - 4

        svg.append(
            f'<path d="{path_d}" fill="none" stroke="{th["muted"]}" stroke-width="1.6"{dashed} marker-end="url(#arrow)"/>'
        )
        if label:
            lw_txt = visual_text_width(label, 11.0) + 12
            svg.append(
                f'<rect x="{mx - lw_txt/2:.1f}" y="{my - 11:.1f}" width="{lw_txt:.1f}" height="17" rx="4" '
                f'fill="{th["surface"]}" stroke="{th["border"]}" stroke-width="0.8"/>'
            )
            svg.append(
                f'<text x="{mx:.1f}" y="{my + 1:.1f}" text-anchor="middle" font-family="{FONT_STACK}" '
                f'font-size="10.5" fill="{th["muted"]}">{escape(label)}</text>'
            )
        drawn_edges += 1

    # Nodes
    for layer in layer_order:
        for n in by_layer[layer]:
            nx, ny, nw, nh, accent = coords[n["id"]]
            svg.append(
                f'<rect x="{nx:.1f}" y="{ny:.1f}" width="{nw:.1f}" height="{nh:.1f}" rx="8" '
                f'fill="{th["surface"]}" stroke="{accent}" stroke-width="1.5"/>'
            )
            lbl = truncate_label(n["label"], nw - 20, 13.5)
            lbl_y = ny + (28 if n["subtitle"] else 38)
            svg.append(
                f'<text x="{nx + nw/2:.1f}" y="{lbl_y:.1f}" text-anchor="middle" font-family="{FONT_STACK}" '
                f'font-size="13.5" font-weight="600" fill="{th["ink"]}">{escape(lbl)}</text>'
            )
            if n["subtitle"]:
                sub = truncate_label(n["subtitle"], nw - 18, 11.0)
                svg.append(
                    f'<text x="{nx + nw/2:.1f}" y="{ny + 49:.1f}" text-anchor="middle" font-family="{FONT_STACK}" '
                    f'font-size="11" fill="{th["muted"]}">{escape(sub)}</text>'
                )
            if n["badge"]:
                bw = visual_text_width(n["badge"], 9.5) + 12
                svg.append(
                    f'<rect x="{nx + nw - bw - 6:.1f}" y="{ny - 9:.1f}" width="{bw:.1f}" height="16" rx="8" fill="{accent}"/>'
                )
                svg.append(
                    f'<text x="{nx + nw - bw/2 - 6:.1f}" y="{ny + 2.5:.1f}" text-anchor="middle" '
                    f'font-family="{FONT_STACK}" font-size="9.5" font-weight="600" fill="#FFFFFF">{escape(n["badge"])}</text>'
                )

    svg.append("</svg>")
    return {
        "svg": "\n".join(svg),
        "width": canvas_w,
        "height": canvas_h,
        "layer_count": len(layer_order),
        "node_count": len(coords),
        "edge_count": drawn_edges,
    }


def render_data_chart_svg(
    *,
    title: str,
    chart_type: str,
    labels: list[str],
    series: list[dict[str, Any]],
    unit: str = "",
    theme_name: str = "editorial",
    subtitle: str = "",
) -> dict[str, Any]:
    """Render deterministic publication-grade bar, grouped_bar, line, or comparison_matrix SVG."""
    th = THEMES.get(theme_name, THEMES["editorial"])
    palette = th["palette"]
    ctype = (chart_type or "bar").lower().strip()

    if not labels or not series:
        raise ValueError("Both 'labels' and 'series' must be non-empty.")

    if ctype == "comparison_matrix":
        return _render_comparison_matrix_svg(title, labels, series, unit, th, subtitle)

    width = max(720, 140 + len(labels) * 96)
    height = 420
    left, right, top, bottom = 78, 34, 96, 74
    plot_w = width - left - right
    plot_h = height - top - bottom

    all_vals = [float(v) for s in series for v in (s.get("values") or [])]
    max_val = max(all_vals) if all_vals else 1.0
    min_val = min(0.0, min(all_vals) if all_vals else 0.0)
    span = max(1e-9, max_val - min_val)
    # Round nice upper tick
    step = 10 ** math.floor(math.log10(span / 4.0)) if span > 0 else 1.0
    for mult in (1.0, 2.0, 2.5, 5.0, 10.0):
        if step * mult * 4.5 >= span:
            step = step * mult
            break
    y_max = math.ceil(max_val / step) * step if max_val > 0 else step
    y_min = math.floor(min_val / step) * step if min_val < 0 else 0.0
    y_span = max(1e-9, y_max - y_min)

    def y_px(val: float) -> float:
        return top + plot_h - ((val - y_min) / y_span) * plot_h

    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{escape(title)}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="12" fill="{th["bg"]}"/>',
        f'<text x="32" y="34" font-family="{FONT_STACK}" font-size="18" font-weight="700" fill="{th["ink"]}">{escape(title)}</text>',
    ]
    if subtitle:
        svg.append(f'<text x="32" y="54" font-family="{FONT_STACK}" font-size="12" fill="{th["muted"]}">{escape(subtitle)}</text>')

    # Legend
    lx = 32.0
    ly = 74.0
    for s_idx, s in enumerate(series):
        color = palette[s_idx % len(palette)]
        sname = str(s.get("name") or f"Series {s_idx + 1}")
        svg.append(f'<rect x="{lx:.1f}" y="{ly - 9:.1f}" width="12" height="12" rx="3" fill="{color}"/>')
        svg.append(f'<text x="{lx + 17:.1f}" y="{ly + 1:.1f}" font-family="{FONT_STACK}" font-size="12" fill="{th["ink"]}">{escape(sname)}</text>')
        lx += visual_text_width(sname, 12.0) + 38

    # Horizontal gridlines + Y ticks
    ticks = 5
    for i in range(ticks + 1):
        val = y_min + y_span * (i / ticks)
        yy = y_px(val)
        svg.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{width - right}" y2="{yy:.1f}" stroke="{th["grid"]}" stroke-width="1"/>')
        val_txt = f"{val:.0f}" if abs(val - round(val)) < 1e-6 else f"{val:.1f}"
        svg.append(
            f'<text x="{left - 10}" y="{yy + 4:.1f}" text-anchor="end" font-family="{FONT_STACK}" '
            f'font-size="11" fill="{th["muted"]}">{escape(val_txt)}{escape(unit)}</text>'
        )

    zero_y = y_px(0.0)
    svg.append(f'<line x1="{left}" y1="{zero_y:.1f}" x2="{width - right}" y2="{zero_y:.1f}" stroke="{th["border"]}" stroke-width="1.4"/>')

    slot_w = plot_w / len(labels)
    if ctype in ("bar", "grouped_bar"):
        n_ser = len(series)
        group_w = slot_w * 0.68
        bar_w = max(14.0, (group_w - (n_ser - 1) * 5.0) / n_ser)
        for i, lbl in enumerate(labels):
            cx = left + (i + 0.5) * slot_w
            start_x = cx - (n_ser * bar_w + (n_ser - 1) * 5.0) / 2.0
            for s_idx, s in enumerate(series):
                vals = s.get("values") or []
                v = float(vals[i]) if i < len(vals) else 0.0
                color = palette[s_idx % len(palette)]
                bx = start_x + s_idx * (bar_w + 5.0)
                by = y_px(max(0.0, v))
                bh = abs(y_px(v) - zero_y)
                svg.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{max(1.0, bh):.1f}" rx="4" fill="{color}"/>')
                v_str = f"{v:.1f}" if abs(v - round(v)) >= 0.05 else f"{v:.0f}"
                svg.append(
                    f'<text x="{bx + bar_w/2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-family="{FONT_STACK}" '
                    f'font-size="10.5" font-weight="600" fill="{th["ink"]}">{escape(v_str)}{escape(unit)}</text>'
                )
            short_lbl = truncate_label(lbl, slot_w - 8, 12.0)
            svg.append(
                f'<text x="{cx:.1f}" y="{height - bottom + 24}" text-anchor="middle" font-family="{FONT_STACK}" '
                f'font-size="12" fill="{th["ink"]}">{escape(short_lbl)}</text>'
            )
    else:  # line chart
        for s_idx, s in enumerate(series):
            color = palette[s_idx % len(palette)]
            vals = s.get("values") or []
            pts: list[tuple[float, float, float]] = []
            for i in range(len(labels)):
                v = float(vals[i]) if i < len(vals) else 0.0
                px = left + (i + 0.5) * slot_w
                py = y_px(v)
                pts.append((px, py, v))
            d_path = " ".join(f"{'M' if idx == 0 else 'L'} {px:.1f} {py:.1f}" for idx, (px, py, _) in enumerate(pts))
            svg.append(f'<path d="{d_path}" fill="none" stroke="{color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>')
            for px, py, v in pts:
                svg.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{th["surface"]}" stroke="{color}" stroke-width="2.4"/>')
                v_str = f"{v:.1f}" if abs(v - round(v)) >= 0.05 else f"{v:.0f}"
                svg.append(
                    f'<text x="{px:.1f}" y="{py - 10:.1f}" text-anchor="middle" font-family="{FONT_STACK}" '
                    f'font-size="10.5" font-weight="600" fill="{th["ink"]}">{escape(v_str)}{escape(unit)}</text>'
                )
        for i, lbl in enumerate(labels):
            cx = left + (i + 0.5) * slot_w
            short_lbl = truncate_label(lbl, slot_w - 8, 12.0)
            svg.append(
                f'<text x="{cx:.1f}" y="{height - bottom + 24}" text-anchor="middle" font-family="{FONT_STACK}" '
                f'font-size="12" fill="{th["ink"]}">{escape(short_lbl)}</text>'
            )

    svg.append("</svg>")
    return {"svg": "\n".join(svg), "width": width, "height": height, "chart_type": ctype, "series_count": len(series)}


def _render_comparison_matrix_svg(
    title: str,
    labels: list[str],
    series: list[dict[str, Any]],
    unit: str,
    th: dict[str, Any],
    subtitle: str,
) -> dict[str, Any]:
    col_w = 155
    first_col_w = 190
    row_h = 42
    pad = 28
    head_h = 74 if subtitle else 54
    width = pad * 2 + first_col_w + len(series) * col_w
    height = head_h + (len(labels) + 1) * row_h + 24

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{escape(title)}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="12" fill="{th["bg"]}"/>',
        f'<text x="{pad}" y="32" font-family="{FONT_STACK}" font-size="18" font-weight="700" fill="{th["ink"]}">{escape(title)}</text>',
    ]
    if subtitle:
        svg.append(f'<text x="{pad}" y="52" font-family="{FONT_STACK}" font-size="12" fill="{th["muted"]}">{escape(subtitle)}</text>')

    y0 = head_h
    # Header row
    svg.append(f'<rect x="{pad}" y="{y0}" width="{width - pad*2}" height="{row_h}" rx="6" fill="{th["layer_bg"]}" stroke="{th["border"]}"/>')
    svg.append(f'<text x="{pad + 14}" y="{y0 + 26}" font-family="{FONT_STACK}" font-size="12.5" font-weight="700" fill="{th["ink"]}">Metric / Dimension</text>')
    for s_idx, s in enumerate(series):
        cx = pad + first_col_w + s_idx * col_w + col_w / 2
        accent = th["palette"][s_idx % len(th["palette"])]
        sname = truncate_label(str(s.get("name") or f"Option {s_idx + 1}"), col_w - 16, 12.5)
        svg.append(f'<text x="{cx:.1f}" y="{y0 + 26}" text-anchor="middle" font-family="{FONT_STACK}" font-size="12.5" font-weight="700" fill="{accent}">{escape(sname)}</text>')

    for r_idx, lbl in enumerate(labels):
        ry = y0 + (r_idx + 1) * row_h
        fill = th["surface"] if r_idx % 2 == 0 else th["bg"]
        svg.append(f'<rect x="{pad}" y="{ry}" width="{width - pad*2}" height="{row_h}" fill="{fill}" stroke="{th["border"]}" stroke-width="0.7"/>')
        svg.append(f'<text x="{pad + 14}" y="{ry + 26}" font-family="{FONT_STACK}" font-size="12.5" fill="{th["ink"]}">{escape(truncate_label(lbl, first_col_w - 22, 12.5))}</text>')
        for s_idx, s in enumerate(series):
            vals = s.get("values") or []
            raw_v = vals[r_idx] if r_idx < len(vals) else "—"
            val_txt = f"{raw_v}{unit}" if isinstance(raw_v, (int, float)) else str(raw_v)
            cx = pad + first_col_w + s_idx * col_w + col_w / 2
            svg.append(f'<text x="{cx:.1f}" y="{ry + 26}" text-anchor="middle" font-family="{FONT_STACK}" font-size="12.5" font-weight="600" fill="{th["ink"]}">{escape(truncate_label(val_txt, col_w - 14, 12.5))}</text>')

    svg.append("</svg>")
    return {"svg": "\n".join(svg), "width": width, "height": height, "chart_type": "comparison_matrix", "series_count": len(series)}
