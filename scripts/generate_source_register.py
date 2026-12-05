#!/usr/bin/env python3
"""Generate a human-readable official-source register (spec §5.4 / §21).

Writes docs/operations/source-register.md from the verified sources/rules in the
rule JSON files.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from vmip.platform_intelligence.loader import load_all  # noqa: E402


def main() -> None:
    lines = ["# Official Source Register", "",
             "Generated from the platform rule files. Re-verify before each release.", ""]
    for bundle in load_all():
        p = bundle["platform"]
        lines.append(f"## {p['name']} (`{p['slug']}`) — {p['marketplace_type']}")
        lines.append("")
        lines.append("| Source | Status | Checked | Published |")
        lines.append("|---|---|---|---|")
        for s in bundle.get("sources", []):
            lines.append(f"| [{s['title']}]({s['url']}) | {s.get('status','?')} "
                         f"| {s.get('checked_at','?')} | {s.get('published_at') or '—'} |")
        lines.append("")
        lines.append("| Rule | Category | Severity | Verification | Last verified |")
        lines.append("|---|---|---|---|---|")
        for r in bundle.get("rules", []):
            lines.append(f"| {r['rule_title']} | {r['category']} | {r['severity']} "
                         f"| {r['verification_status']} | {r.get('last_verified_at') or '—'} |")
        lines.append("")
    out = ROOT / "docs" / "operations" / "source-register.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
