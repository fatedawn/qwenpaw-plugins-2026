#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Multi-source financial cross-check conflict detector (ported from fatedawn/ai-stock-research lean_xcheck.ts)."""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any


DEFAULT_THRESHOLDS: dict[str, float] = {
    "price": 0.01,        # 1%
    "market_cap": 0.03,   # 3%
    "revenue": 0.02,      # 2%
    "net_profit": 0.03,   # 3%
    "deducted_profit": 0.03,
    "pe": 0.08,           # 8%
    "eps": 0.03,          # 3%
    "ocf": 0.03,          # 3%
}


def cross_check(records: list[dict[str, Any]], thresholds: dict[str, float] | None = None) -> dict[str, Any]:
    th = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    results: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []

    for rec in records:
        metric = str(rec.get("metric") or "").strip().lower()
        period = str(rec.get("period") or "")
        src_a = str(rec.get("source_a") or "source_a")
        src_b = str(rec.get("source_b") or "source_b")
        val_a = float(rec["value_a"])
        val_b = float(rec["value_b"])
        unit = str(rec.get("unit") or "")
        limit = float(rec.get("threshold", th.get(metric, 0.03)))

        denom = max(abs(val_a), abs(val_b))
        rel_diff = 0.0 if denom == 0.0 else abs(val_a - val_b) / denom
        sign_flip = (val_a > 0 and val_b < 0) or (val_a < 0 and val_b > 0)
        status = "CONFLICT" if (sign_flip or rel_diff > limit) else "PASS"

        entry = {
            "metric": metric,
            "period": period,
            "unit": unit,
            "source_a": src_a,
            "value_a": val_a,
            "source_b": src_b,
            "value_b": val_b,
            "abs_diff": round(val_a - val_b, 6),
            "rel_diff_pct": round(rel_diff * 100.0, 2),
            "threshold_pct": round(limit * 100.0, 2),
            "sign_flip": sign_flip,
            "status": status,
        }
        results.append(entry)
        if status == "CONFLICT":
            conflicts.append(entry)

    return {
        "total_checked": len(results),
        "conflict_count": len(conflicts),
        "overall_status": "CONFLICT_DETECTED" if conflicts else "ALL_PASS",
        "results": results,
        "conflicts": conflicts,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Multi-source financial cross-check conflict detector")
    ap.add_argument("--input", help="Path to JSON array of cross-check records (or '-' for stdin)")
    ap.add_argument("--json", dest="raw_json", help="Inline JSON array of cross-check records")
    args = ap.parse_args(argv)

    if args.raw_json:
        records = json.loads(args.raw_json)
    elif args.input and args.input != "-":
        with open(args.input, "r", encoding="utf-8") as f:
            records = json.load(f)
    else:
        records = json.load(sys.stdin)

    report = cross_check(records)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if report["conflict_count"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
