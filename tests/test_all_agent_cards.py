# -*- coding: utf-8 -*-
"""Deterministic verification of all 3 Track 1 Agent Cards (3 reproducible cases x 3 cards = 9 cases)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys


CARDS_ROOT = Path(__file__).resolve().parent.parent / "agent-cards"
PY = sys.executable


def _run_py(script: Path, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PY, str(script), *args],
        input=stdin_text,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )


def test_card1_lean_financial_report_analyst_three_cases():
    calc_cli = CARDS_ROOT / "lean-financial-report-analyst/skills/lean-earnings-calc/scripts/calc/cli.py"
    xcheck = CARDS_ROOT / "lean-financial-report-analyst/skills/lean-earnings-calc/scripts/xcheck.py"

    # Case 1: Cumulative -> single quarters -> TTM -> TTM YoY -> QoQ -> ratio (non-recurring gain divergence)
    cum_rev = [
        {"period": "2024-03-31", "value": 100.0}, {"period": "2024-06-30", "value": 210.0},
        {"period": "2024-09-30", "value": 330.0}, {"period": "2024-12-31", "value": 460.0},
        {"period": "2025-03-31", "value": 120.0}, {"period": "2025-06-30", "value": 255.0},
        {"period": "2025-09-30", "value": 405.0}, {"period": "2025-12-31", "value": 570.0},
    ]
    r_q = _run_py(calc_cli, ["quarterize", "--args", json.dumps({"cumulative": cum_rev, "unit": "亿元", "money": True}), "--evidence", "ev-111111"])
    assert r_q.returncode == 0, r_q.stderr + r_q.stdout
    q_data = json.loads(r_q.stdout)
    assert q_data["calculation_id"].startswith("calc-")
    assert q_data["output"]["status"] == "ok"
    single_qs = [{"period": s["period"], "value": s["value"]} for s in q_data["output"]["details"]["series"]]
    assert len(single_qs) == 8
    # Verify 2025-12-31 single quarter = 570 - 405 = 165亿元
    assert single_qs[-1]["value"] == 165.0
    r_ttm = _run_py(calc_cli, [
        "ttm_yoy",
        "--args", json.dumps({"single_quarters": single_qs, "end_period": "2025-12-31", "unit": "亿元", "money": True}),
        "--calc", q_data["calculation_id"],
    ])
    assert r_ttm.returncode == 0, r_ttm.stdout
    ttm_data = json.loads(r_ttm.stdout)
    assert ttm_data["output"]["status"] == "ok"
    # (570 / 460 - 1) = 23.91% (or 23.91 depending on percentage/decimal unit)
    ttm_val = ttm_data["output"]["value"]
    assert abs(ttm_val - 23.913) < 0.05 or abs(ttm_val - 0.23913) < 0.002

    # Non-recurring gain check: parent 150 vs deducted 110 -> ratio = 73.3% (divergence > 20%)
    r_rat = _run_py(calc_cli, [
        "ratio",
        "--args", json.dumps({"numerator": 110.0, "denominator": 150.0, "label": "扣非占归母比", "unit_in": "亿元"}),
        "--evidence", "ev-222222",
    ])
    assert r_rat.returncode == 0
    rat_val = json.loads(r_rat.stdout)["output"]["value"]
    assert abs(rat_val - 73.333) < 0.1 or abs(rat_val - (110.0 / 150.0)) < 1e-3

    # Case 2: Multi-source conflict detection (revenue 0.2% PASS vs net profit 6.8% CONFLICT)
    pairs = [
        {"metric": "revenue", "period": "2025-12-31", "unit": "亿元", "source_a": "交易所年报", "value_a": 570.0, "source_b": "第三方终端", "value_b": 571.1},
        {"metric": "net_profit", "period": "2025-12-31", "unit": "亿元", "source_a": "交易所年报", "value_a": 68.5, "source_b": "第三方终端", "value_b": 73.5},
    ]
    r_xc = _run_py(xcheck, ["--json", json.dumps(pairs, ensure_ascii=False)])
    assert r_xc.returncode == 2
    xc_data = json.loads(r_xc.stdout)
    assert xc_data["overall_status"] == "CONFLICT_DETECTED"
    assert xc_data["conflict_count"] == 1
    assert xc_data["conflicts"][0]["metric"] == "net_profit"

    # Case 3: Boundary anti-hallucination (missing quarter -> not_meaningful; negative profit -> not_meaningful PE)
    r_missing = _run_py(calc_cli, [
        "ttm_sum",
        "--args", json.dumps({"single_quarters": single_qs[:3], "end_period": "2024-09-30", "unit": "亿元", "money": True}),
        "--evidence", "ev-333333",
    ])
    assert r_missing.returncode == 2
    assert json.loads(r_missing.stdout)["output"]["status"] == "not_meaningful"

    r_neg_pe = _run_py(calc_cli, [
        "pe_deducted_annualized",
        "--args", json.dumps({"total_market_cap": 200.0, "cap_unit": "亿元", "latest_quarter_deducted_profit": -1.5, "profit_unit": "亿元"}),
        "--evidence", "ev-444444",
    ])
    assert r_neg_pe.returncode == 2
    assert json.loads(r_neg_pe.stdout)["output"]["status"] == "not_meaningful"


def test_card2_doc_share_privacy_guard_three_cases(tmp_path: Path):
    script = CARDS_ROOT / "doc-share-privacy-guard/skills/privacy-redaction-audit/scripts/privacy_audit.py"

    # Case 1: Mixed ops/presales doc with valid GB 11643-1999 ID + fake 18-digit order ID + secrets + custom term
    # Valid checksum synthetic test ID: 11010519491231002X (classic GB 11643 standard example!)
    dirty_doc = """项目交付排障纪要（客户：星辰量子科技）
联系人手机：13800138000，邮箱：ops@example-corp.cn
经办人身份证：11010519491231002X，关联订单流水号：202612230000123456
内网节点：192.168.10.24，备用库：postgres://admin:S3cr3tPass!@10.0.4.12:5432/prod
临时令牌：sk-test998877665544332211
"""
    out_file = tmp_path / "case1_redacted.md"
    r1 = _run_py(script, ["--output", str(out_file), "--custom-terms", "星辰量子科技"], stdin_text=dirty_doc)
    assert r1.returncode == 0, r1.stderr + r1.stdout
    rep1 = json.loads(r1.stdout)
    assert rep1["safe_to_share"] is True
    assert rep1["residual_leak_count"] == 0
    red1 = out_file.read_text(encoding="utf-8")
    assert "202612230000123456" in red1  # Regular 18-digit order ID preserved (no false positive!)
    assert "11010519491231002X" not in red1
    assert "13800138000" not in red1
    assert "S3cr3tPass!" not in red1
    assert "sk-test998877665544332211" not in red1
    assert "星辰量子科技" not in red1
    assert "[CN_ID_CARD_1]" in red1 and "[CUSTOM_TERM_1]" in red1

    # Case 2: Consistent semantic placeholders across repeated occurrences
    repeat_doc = "第1次告警来源 10.20.30.40 联系 13912345678。\n恢复验证仍由 10.20.30.40 节点确认，回访 13912345678。\n"
    out2 = tmp_path / "case2_redacted.md"
    r2 = _run_py(script, ["--output", str(out2)], stdin_text=repeat_doc)
    assert r2.returncode == 0
    rep2 = json.loads(r2.stdout)
    assert rep2["total_findings"] == 4 and rep2["unique_entities"] == 2
    red2 = out2.read_text(encoding="utf-8")
    assert red2.count("[INTERNAL_IP_1]") == 2
    assert red2.count("[CN_PHONE_1]") == 2

    # Case 3: Clean public document -> zero false positives, byte-identical SHA-256
    clean_doc = "# Public Release v2.3.1\nVisit https://github.com/agentscope-ai/QwenPaw for docs.\nOrder ref: 902612230000999999.\n"
    r3 = _run_py(script, [], stdin_text=clean_doc)
    assert r3.returncode == 0
    rep3 = json.loads(r3.stdout)
    assert rep3["total_findings"] == 0 and rep3["unchanged"] is True


def test_card3_tianji_storyboard_director_three_cases():
    linter = CARDS_ROOT / "tianji-storyboard-director/skills/tianji-storyboard-prompt/scripts/lint_storyboard.py"

    # Case 1: Clean Seedance 2.5 15s 9:16 3D anime storyboard -> 100/100 PASS
    sb_25 = """[全局] 时长15秒，画幅9:16；外门弟子在藏经阁举起残玉触发古阵觉醒，3D国漫仙侠写意风格，排除写实、真人、塑料CG。
[角色] 定义主角「林渊」：少年感｜高马尾黑发｜眉间淡疤｜灰青外门道袍｜腰间残玉。不继承参考图背景，全程同一张脸、同一套衣服。
[分镜]
[0-3秒] 中近景缓推，林渊驻足书架前，手指摩挲残玉，周围尘埃微浮，保持无字幕。
[3-7秒] 近景切特写，残玉亮起青光，林渊瞳孔收缩后抬眼，林渊（低沉）：{古阵竟认主了}。
[7-11秒] 低角度仰拍拉远，藏经阁穹顶符文旋转，风声呼啸，青光笼罩石柱。
[11-15秒] 环绕镜头定格高潮，林渊衣袂翻飞，眼神坚定，硬切黑场。
[负面] 换脸、多余手指、扭曲手部、写实真人质感、字幕、水印、Logo、乱码文字。
"""
    r1 = _run_py(linter, ["--model", "seedance-2.5", "--duration", "15", "--aspect", "9:16", "--medium", "漫剧"], stdin_text=sb_25)
    assert r1.returncode == 0, r1.stdout
    d1 = json.loads(r1.stdout)
    assert d1["passed"] is True and d1["score"] == 100 and d1["segment_count"] == 4

    # Case 2: Clean Seedance 2.0 4:3 MiniDV live-action storyboard (shot numbers, zero seconds)
    sb_20 = """[全局] 画幅4:3，2000年代初家用MiniDV手持纪实风格，校园午后走廊偶遇，无稳定器、无调色大片感。
[角色] 定义「周明」与「陈夏」：蓝白校服，不继承参考图背景，全程同一张脸。
[分镜]
镜头1：手持中景跟拍，日光穿过窗棂，陈夏抱书本转身，自动对焦轻微搜索。
镜头2：近景切特写，纸页散落，周明俯身拾起递出，周明（轻声）：{你的笔记本掉了}。
镜头3：过肩中景，陈夏抬头微笑接过，走廊远处下课铃响，硬切黑场。
[负面] 换脸、多余手指、道具瞬移、字幕、水印、Logo。
"""
    r2 = _run_py(linter, ["--model", "seedance-2.0", "--duration", "12", "--aspect", "4:3", "--medium", "真人"], stdin_text=sb_20)
    assert r2.returncode == 0, r2.stdout
    d2 = json.loads(r2.stdout)
    assert d2["passed"] is True and d2["error_count"] == 0 and d2["segment_count"] == 3

    # Case 3: Defective storyboard -> catches all 5 defect rules deterministically
    sb_bad = """[全局] 固定机位拍摄同时使用动态视角环绕，时长15秒。
[分镜]
[0-4秒] 主角出场，主角（激动）：{今天我一定要在这个地方把所有的秘密都彻底说个一清二楚}。
[6-12秒] 镜头切远景，没有负向模块也没有画风约束。
"""
    r3 = _run_py(linter, ["--model", "seedance-2.5", "--duration", "15", "--aspect", "9:16", "--medium", "漫剧"], stdin_text=sb_bad)
    assert r3.returncode == 2
    d3 = json.loads(r3.stdout)
    rules_hit = {v["rule"] for v in d3["violations"]}
    assert "R01_SKELETON" in rules_hit
    assert "R02_GAP_OR_OVERLAP" in rules_hit
    assert "R02_DURATION_MISMATCH" in rules_hit
    assert "R07_DIALOGUE_TOO_LONG" in rules_hit
    assert "R09_CAMERA_CONTRADICTION" in rules_hit
    assert "R13_ANIME_STYLE_GUARD" in rules_hit
    assert "R14_VERTICAL_NO_SUBTITLE" in rules_hit
