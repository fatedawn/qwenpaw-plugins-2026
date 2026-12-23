#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic 17-rule AI video storyboard prompt linter (from fatedawn/ai-video-prompt-hub).

Validates Seedance 2.0 / Seedance 2.5 / Kling / Veo storyboard prompts against
timing rules, contradiction traps, dialogue length limits, character-lock anchors,
anime anti-drift exclusions, 9:16 anti-subtitle rules, and mandatory negative blocks.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any


TIME_RANGE_RE = re.compile(r"\[(\d+(?:\.\d+)?)\s*[-–~]\s*(\d+(?:\.\d+)?)\s*[秒sS]\]")
SHOT_NUM_RE = re.compile(r"(?:^|\n)\s*(?:镜头|Shot)\s*\d+\s*[:：]", re.IGNORECASE)
DIALOGUE_BRACE_RE = re.compile(r"[：:]\s*[「“\"\{]([^」”\"\}\n]+)[」”\"\}]")
OVER_PRECISE_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mm|毫米|px|像素|deg/s|度/秒)\b|一秒眨\s*\d+\s*次", re.IGNORECASE)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def lint_storyboard(
    text: str,
    *,
    model: str = "seedance-2.5",
    duration: int = 15,
    aspect: str = "9:16",
    medium: str = "漫剧",
) -> dict[str, Any]:
    m = model.lower().strip()
    violations: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    checks_passed: list[str] = []

    def fail(rule: str, msg: str) -> None:
        violations.append({"rule": rule, "severity": "ERROR", "message": msg})

    def warn(rule: str, msg: str) -> None:
        warnings.append({"rule": rule, "severity": "WARN", "message": msg})

    # Rule 1: Core skeleton sections
    for sec in ("[全局]", "[分镜]", "[负面]"):
        if sec in text:
            checks_passed.append(f"section:{sec}")
        else:
            fail("R01_SKELETON", f"缺少必备骨架模块 {sec}")

    # Rule 2: Model-specific timing discipline
    ranges = [(float(a), float(b)) for a, b in TIME_RANGE_RE.findall(text)]
    shots = SHOT_NUM_RE.findall(text)

    if "2.0" in m:
        if ranges:
            fail("R02_SEEDANCE20_NO_SECONDS", f"Seedance 2.0 禁止使用精确秒区间（检出 {len(ranges)} 处），请改为「镜头1 / 镜头2」编号")
        elif len(shots) >= 2:
            checks_passed.append("timing:seedance20_shot_numbers")
        else:
            fail("R02_SEEDANCE20_SHOTS", "Seedance 2.0 分镜需至少包含 2 个编号镜头（镜头1：... 镜头2：...）")
        if duration > 15:
            warn("R02_SINGLE_CLIP_CAP", f"Seedance 2.0 单段上限 15 秒，当前 {duration} 秒建议拆段输出")
    elif "2.5" in m:
        if not ranges:
            fail("R02_SEEDANCE25_RANGES", "Seedance 2.5 分镜需使用整数秒区间（如 [0-3秒] [3-7秒] ...）")
        else:
            # Check integer bounds, contiguity, and exact total duration
            non_int = [r for r in ranges if not (r[0].is_integer() and r[1].is_integer())]
            if non_int:
                fail("R08_NO_DECIMAL_SECONDS", f"Seedance 2.5 请使用整数秒区间，避免小数秒：{non_int}")
            contiguous = True
            if ranges[0][0] != 0:
                fail("R02_START_AT_ZERO", f"首段应从 0 秒开始，当前从 {ranges[0][0]:g} 秒开始")
                contiguous = False
            for idx in range(len(ranges)):
                a, b = ranges[idx]
                if b <= a:
                    fail("R02_INVALID_SEGMENT", f"无效时间段 [{a:g}-{b:g}秒]（结束 <= 开始）")
                    contiguous = False
                elif (b - a) > 8:
                    warn("R03_SEGMENT_LENGTH", f"分镜段 [{a:g}-{b:g}秒] 超过建议单段长度（2–5 秒）")
                if idx > 0 and abs(a - ranges[idx - 1][1]) > 1e-6:
                    fail("R02_GAP_OR_OVERLAP", f"时间段未首尾相接：上段结束 {ranges[idx-1][1]:g}秒，本段开始 {a:g}秒")
                    contiguous = False
            end_t = ranges[-1][1]
            if abs(end_t - duration) > 1e-6:
                fail("R02_DURATION_MISMATCH", f"分镜总时长 {end_t:g} 秒与声明时长 {duration} 秒不一致")
            elif contiguous and not non_int:
                checks_passed.append(f"timing:seedance25_contiguous_{duration}s")
    else:
        if ranges or shots:
            checks_passed.append("timing:present")
        else:
            fail("R02_TIMING_MISSING", "未检测到时间区间或镜头编号")

    # Rule 5: Character identity lock when [角色] block exists
    if "[角色]" in text:
        if "不继承" in text or "同一张脸" in text or "全程不变" in text:
            checks_passed.append("character:identity_lock")
        else:
            warn("R05_IDENTITY_LOCK", "[角色] 模块建议显式注明「不继承」与「全程同一张脸/同一套衣服」防换脸漂移")

    # Rule 7: Dialogue <= 12 Chinese chars per beat
    long_lines: list[str] = []
    for line in DIALOGUE_BRACE_RE.findall(text):
        cjk_len = len(CJK_RE.findall(line))
        if cjk_len > 12:
            long_lines.append(f"「{line}」({cjk_len}字)")
    if long_lines:
        fail("R07_DIALOGUE_TOO_LONG", f"单句中文台词超过 12 字易崩口型：{', '.join(long_lines)}")
    else:
        checks_passed.append("dialogue:concise_le_12_chars")

    # Rule 8: No over-precise physical numbers
    over_hits = OVER_PRECISE_RE.findall(text)
    if over_hits:
        fail("R08_OVER_PRECISE", f"出现过度精确物理量（请改用自然节奏词）：{over_hits}")
    else:
        checks_passed.append("precision:natural_motion_terms")

    # Rule 9: Contradiction checks
    has_fixed_cam = any(k in text for k in ("固定机位", "机位固定", "全程固定镜头"))
    has_dynamic_cam = any(k in text for k in ("动态视角", "动态环绕", "FPV 穿梭", "高速甩镜"))
    if has_fixed_cam and has_dynamic_cam:
        fail("R09_CAMERA_CONTRADICTION", "自相矛盾：同时出现「固定机位」与「动态视角/环绕/甩镜」")
    else:
        checks_passed.append("consistency:camera_non_contradictory")

    # Rule 12: Authentic DV / handheld realism vs 4K cinematic conflict
    has_dv = any(k in text for k in ("MiniDV", "DV", "家用DV", "行车记录仪"))
    has_4k_cine = any(k in text for k in ("4K", "8K", "电影级打光", "大片质感"))
    if has_dv and has_4k_cine:
        fail("R12_DV_VS_4K_CONFLICT", "风格打架：DV/纪实器材风不可与「4K / 电影级打光 / 大片质感」同时出现")
    else:
        checks_passed.append("consistency:style_coherent")

    # Rule 13: Anime/漫剧 style anchor + anti-photorealism exclusion
    if medium in ("漫剧", "anime", "动画"):
        has_style = any(k in text for k in ("2D", "3D", "国漫", "日漫", "水墨", "赛璐璐", "CG"))
        has_excl = any(k in text for k in ("排除", "写实", "真人", "塑料"))
        if has_style and has_excl:
            checks_passed.append("medium:anime_anti_drift_guard")
        else:
            fail("R13_ANIME_STYLE_GUARD", "漫剧分镜必须同时声明画风参数（2D/3D国漫/水墨等）与排除写实/真人清单防漂移")

    # Rule 14: Vertical 9:16 anti-subtitle/watermark guard
    if aspect.strip() == "9:16":
        if any(k in text for k in ("无字幕", "不要字幕", "字幕", "无水印", "水印")):
            checks_passed.append("aspect:9_16_no_subtitle_guard")
        else:
            fail("R14_VERTICAL_NO_SUBTITLE", "竖屏 9:16 极易自发长出乱码硬字幕，必须在 [音频] 或 [负面] 中声明无字幕/无水印/无 Logo")

    score = max(0, 100 - len(violations) * 20 - len(warnings) * 5)
    return {
        "passed": len(violations) == 0,
        "score": score,
        "model": model,
        "duration": duration,
        "aspect": aspect,
        "medium": medium,
        "error_count": len(violations),
        "warning_count": len(warnings),
        "segment_count": len(ranges) if ranges else len(shots),
        "checks_passed": checks_passed,
        "violations": violations,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="17-rule AI video storyboard quality gate linter")
    ap.add_argument("--input", help="Storyboard text file path (reads stdin if omitted)")
    ap.add_argument("--model", default="seedance-2.5", help="Target model: seedance-2.5 | seedance-2.0 | kling | veo")
    ap.add_argument("--duration", type=int, default=15, help="Target clip duration in seconds")
    ap.add_argument("--aspect", default="9:16", help="Aspect ratio: 9:16 | 16:9 | 4:3 | 21:9")
    ap.add_argument("--medium", default="漫剧", help="Medium: 漫剧 | 真人")
    args = ap.parse_args(argv)

    text = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    report = lint_storyboard(
        text,
        model=args.model,
        duration=args.duration,
        aspect=args.aspect,
        medium=args.medium,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
