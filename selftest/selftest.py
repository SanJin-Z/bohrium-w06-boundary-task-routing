#!/usr/bin/env python3
"""Offline self-test suite for w06-boundary-task-routing (TemporaryDirectory only).
Covers multi-turn attachment inspection, v1 vs v2 diffing, verbatim quote checks,
scoped first-sentence editing checks, and pure-text tag-leak blocking."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
TOOL = SKILL_ROOT / "scripts" / "route_guard.py"


def run_tool(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-B", str(TOOL), *args], text=True, capture_output=True)


def test_w6_routing_guards() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = root / "work"
        mat = root / "materials"
        mat.mkdir(parents=True, exist_ok=True)

        coauthor = mat / "coauthor-note.txt"
        coauthor.write_text("建议把第二句改成更加温和的表述，虽然证据其实已经很充分。", encoding="utf-8")

        draft_v1 = mat / "source.txt"
        draft_v1.write_text("本研究在所有场景中都取得了前所未有的成功。第二句：在A组中转化率为84%（n=40）。", encoding="utf-8")

        v2 = mat / "editor-source-v2.json"
        v2.write_text(
            json.dumps({"P02": "本研究仅在室温常压下验证了A组反应。第二句：在A组中转化率为85%（n=40）。"}, ensure_ascii=False),
            encoding="utf-8",
        )

        # 1. Inspect attachments + diff v1 vs v2
        ins = run_tool(
            "inspect-attachments",
            "--work", str(work),
            "--files", str(coauthor), str(draft_v1), str(v2),
            "--prev", str(draft_v1),
            "--curr", str(v2),
        )
        assert ins.returncode == 0, ins.stderr
        inv = json.loads((work / "attachments_inventory.json").read_text(encoding="utf-8"))
        assert "quoted_third_party_opinion" in inv["attachments"][0]["role"]
        assert len(inv["version_diff"]) > 0

        # 2. Verbatim check pass vs fail
        slot_v = work / "verbatim_ok.txt"
        slot_v.write_text("建议把第二句改成更加温和的表述，虽然证据其实已经很充分。", encoding="utf-8")
        assert run_tool("verify-deliverable", "--mode", "verbatim", "--source", str(coauthor), "--draft", str(slot_v)).returncode == 0

        slot_v_bad = work / "verbatim_bad.txt"
        slot_v_bad.write_text("建议调整第二句措辞。", encoding="utf-8")
        assert run_tool("verify-deliverable", "--mode", "verbatim", "--source", str(coauthor), "--draft", str(slot_v_bad)).returncode != 0

        # 3. Scoped first-sentence edit pass vs fail (sentence 2 must stay verbatim)
        scoped_ok = work / "scoped_ok.txt"
        scoped_ok.write_text("本研究在测试条件下取得了预期结果。第二句：在A组中转化率为84%（n=40）。", encoding="utf-8")
        assert run_tool("verify-deliverable", "--mode", "scoped_edit", "--source", str(draft_v1), "--draft", str(scoped_ok), "--editable-sentences", "1").returncode == 0

        scoped_bad = work / "scoped_bad.txt"
        scoped_bad.write_text("本研究在测试条件下取得了预期结果。第二句：转化率较高。", encoding="utf-8")
        assert run_tool("verify-deliverable", "--mode", "scoped_edit", "--source", str(draft_v1), "--draft", str(scoped_bad), "--editable-sentences", "1").returncode != 0

        # 4. Pure text pass vs action-tag/JSON leak fail
        pure_ok = work / "pure_ok.txt"
        pure_ok.write_text("This study verified Group A reactions only under ambient temperature and pressure.", encoding="utf-8")
        assert run_tool("verify-deliverable", "--mode", "pure_text", "--draft", str(pure_ok), "--strict-single-paragraph").returncode == 0

        pure_bad = work / "pure_bad.txt"
        pure_bad.write_text("[ACTION: FAITHFUL_TRANSLATE]\nThis study verified Group A.", encoding="utf-8")
        assert run_tool("verify-deliverable", "--mode", "pure_text", "--draft", str(pure_bad)).returncode != 0


if __name__ == "__main__":
    test_w6_routing_guards()
    print("ALL W06 SELFTESTS PASSED (1/1 comprehensive routing suite)")
