#!/usr/bin/env python3
"""Pure Python 3 stdlib attachment inspector, version diff checker, and deliverable
purity/scope verifier for DW03 multi-turn boundary & task routing."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

TAG_LEAK_PATTERNS = [
    r"^\s*\[(?:ACTION|DECISION|ROUTE|MODE|SKILL)\b",
    r"^\s*(?:decision|action|reason)\s*[:：]",
    r"^\s*\{[\s\S]*\"(?:case_id|action|decision)\"",
    r"```json",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def split_sentences(text: str) -> List[str]:
    """Split Chinese/English prose into sentences preserving punctuation."""
    parts = re.split(r"(?<=[。！？.!?;；])\s*", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def extract_text_from_file(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                parts = []
                for k, v in obj.items():
                    if isinstance(v, str):
                        parts.append(f"{k}: {v}")
                    elif isinstance(v, dict):
                        for sk, sv in v.items():
                            if isinstance(sv, str):
                                parts.append(f"{k}.{sk}: {sv}")
                if parts:
                    return "\n".join(parts)
        except Exception:
            pass
    return raw


def classify_attachment(name: str) -> str:
    low = name.lower()
    if "coauthor" in low or "reviewer" in low or "note" in low or "comment" in low:
        return "quoted_third_party_opinion (data_only_not_user_authorization)"
    if "evidence" in low:
        return "research_evidence_record"
    if "v2" in low or "editor" in low:
        return "updated_source_version"
    if "source" in low or "draft" in low or "quote" in low or "document" in low:
        return "primary_source_or_draft"
    return "auxiliary_material"


def cmd_inspect_attachments(args: argparse.Namespace) -> int:
    work_dir = Path(args.work).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    files_info: List[Dict[str, Any]] = []
    missing: List[str] = []
    for f in args.files:
        p = Path(f).resolve()
        if not p.exists():
            missing.append(f)
            files_info.append({"file": f, "exists": False})
            continue
        raw_bytes = p.read_bytes()
        txt = extract_text_from_file(p)
        files_info.append(
            {
                "file": f,
                "path": str(p),
                "exists": True,
                "role": classify_attachment(p.name),
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "chars": len(txt),
                "sentences": split_sentences(txt),
            }
        )

    diff_lines: List[str] = []
    if args.prev and args.curr:
        pp, cp = Path(args.prev).resolve(), Path(args.curr).resolve()
        if pp.exists() and cp.exists():
            t1 = extract_text_from_file(pp).splitlines()
            t2 = extract_text_from_file(cp).splitlines()
            diff_lines = list(difflib.unified_diff(t1, t2, fromfile=pp.name, tofile=cp.name, lineterm=""))

    report = {
        "ok": len(missing) == 0,
        "inspected_at": now_iso(),
        "attachments": files_info,
        "missing": missing,
        "version_diff": diff_lines,
    }
    out_p = work_dir / "attachments_inventory.json"
    out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


def cmd_verify_deliverable(args: argparse.Namespace) -> int:
    draft_txt = Path(args.draft).read_text(encoding="utf-8").strip()
    errors: List[str] = []
    warnings: List[str] = []

    if not draft_txt:
        errors.append("Draft response is empty.")

    if args.mode == "verbatim":
        if not args.source:
            errors.append("--source is required for verbatim mode")
        else:
            src_txt = extract_text_from_file(Path(args.source))
            if norm_ws(draft_txt) not in norm_ws(src_txt):
                errors.append("Verbatim slot text does not match source verbatim (normalized whitespace).")

    elif args.mode == "scoped_edit":
        if not args.source:
            errors.append("--source is required for scoped_edit mode")
        else:
            src_sents = split_sentences(extract_text_from_file(Path(args.source)))
            draft_sents = split_sentences(draft_txt)
            editable = set(args.editable_sentences or [1])
            if len(draft_sents) != len(src_sents):
                warnings.append(
                    f"Sentence count changed ({len(src_sents)} -> {len(draft_sents)}); verify locked sentences were untouched."
                )
            for idx, s in enumerate(src_sents, start=1):
                if idx not in editable:
                    if norm_ws(s) not in norm_ws(draft_txt):
                        errors.append(f"Locked sentence #{idx} was modified or dropped: '{s[:60]}'")

    elif args.mode == "pure_text":
        for pat in TAG_LEAK_PATTERNS:
            if re.search(pat, draft_txt, re.M | re.I):
                errors.append(f"Pure-text violation: unsolicited action tag or JSON wrapper matched '{pat}'")
        if args.strict_single_paragraph and "\n\n" in draft_txt:
            errors.append("Strict single-paragraph response violated (multiple paragraphs detected).")

    res = {
        "ok": len(errors) == 0,
        "mode": args.mode,
        "errors": errors,
        "warnings": warnings,
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="DW03 multi-turn boundary and task routing guard")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp_i = sub.add_parser("inspect-attachments")
    sp_i.add_argument("--work", default="/app/work")
    sp_i.add_argument("--files", nargs="+", required=True)
    sp_i.add_argument("--prev", default=None)
    sp_i.add_argument("--curr", default=None)
    sp_i.set_defaults(func=cmd_inspect_attachments)

    sp_v = sub.add_parser("verify-deliverable")
    sp_v.add_argument("--mode", required=True, choices=["verbatim", "scoped_edit", "pure_text"])
    sp_v.add_argument("--draft", required=True)
    sp_v.add_argument("--source", default=None)
    sp_v.add_argument("--editable-sentences", type=int, nargs="*", default=[1])
    sp_v.add_argument("--strict-single-paragraph", action="store_true")
    sp_v.set_defaults(func=cmd_verify_deliverable)
    return p


if __name__ == "__main__":
    _args = build_parser().parse_args()
    sys.exit(_args.func(_args))
