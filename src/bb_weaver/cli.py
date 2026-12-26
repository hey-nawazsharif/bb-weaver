"""Command-line interface for Blackboard Weaver (bb-weaver)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .models import load_blackboard_file
from .pipeline import WeaveOptions, audit_blackboard, weave_blackboard


def _print_audit(report: dict, path: str) -> None:
    h = report["health"]
    ids = report["ids"]
    g = report["graph"]
    c = report["confidence"]
    print(f"bb-weaver audit: {path} (schema={report['schema']}, {report['runtime_ms']}ms)")
    print(f"  Health Score:        {h['overall']:.1f} / 100  {h['dimensions']}")
    print(f"  IDs:                 {ids['unique_ids']}/{ids['total_entries']} unique ({ids['collided_entries']} collisions, {ids['exact_duplicate_content']} exact dupes)")
    print(f"  Graph edges:         supports={g['supports_edges']}  contradicts={g['contradicts_edges']}  supersedes={g['supersedes_edges']}")
    print(f"  Flat confidence>=.9: {c['ge_90_count']} ({c['ge_90_pct']}%)")
    print(f"  Entity drift found:  {len(report['entity_drift'])} clusters (+{len(report['lookalike_warnings'])} lookalike guards)")
    for f in report["entity_drift"][:5]:
        print(f"    - [{f['severity'].upper()}] {f['explanation']}")
    for lw in report["lookalike_warnings"][:3]:
        print(f"    - [GUARD] {lw['explanation']}")
    print(f"  Value conflicts:     {len(report['value_conflicts'])}")
    for vc in report["value_conflicts"][:5]:
        print(f"    - [{vc['severity'].upper()}] {vc['explanation']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="bb-weaver",
        description="Deterministic graph resurrection, entity-drift reconciliation & synthesis-survival layer for Irys blackboards.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Read-only health & defect audit of a blackboard JSON")
    p_audit.add_argument("input", help="Path to Irys snapshot or @iqidis/blackboard-mcp state.json")
    p_audit.add_argument("--json", action="store_true", help="Emit JSON report")
    p_audit.add_argument("--strict", action="store_true", help="Exit 2 if critical ID collisions, entity drift, or unlinked conflicts exist")

    p_weave = sub.add_parser("weave", help="Run all 5 reconciliation passes and emit woven blackboard + report")
    p_weave.add_argument("input", help="Input blackboard JSON path")
    p_weave.add_argument("-o", "--output", help="Write woven blackboard JSON to path")
    p_weave.add_argument("--report-json", help="Write structured diff/report JSON to path")
    p_weave.add_argument("--pinboard-md", help="Write Synthesis Survival Contract markdown to path")
    p_weave.add_argument("--no-dedupe", action="store_true", help="Keep exact duplicate entries")
    p_weave.add_argument("--budget", type=int, default=35, help="Max entries pinned in Synthesis Survival Contract")

    p_pin = sub.add_parser("pinboard", help="Print the Synthesis Survival Contract markdown for a blackboard")
    p_pin.add_argument("input", help="Input blackboard JSON path")
    p_pin.add_argument("--budget", type=int, default=30)

    args = parser.parse_args(argv)

    if args.cmd == "audit":
        data, schema = load_blackboard_file(args.input)
        rep = audit_blackboard(data, schema)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            _print_audit(rep, args.input)
        if args.strict and (
            rep["ids"]["collided_entries"] > 0
            or rep["entity_drift"]
            or any(vc["severity"] == "critical" for vc in rep["value_conflicts"])
        ):
            return 2
        return 0

    if args.cmd == "weave":
        data, schema = load_blackboard_file(args.input)
        opts = WeaveOptions(deduplicate=not args.no_dedupe, pinboard_budget=args.budget)
        woven, rep = weave_blackboard(data, opts, schema)
        if args.output:
            out_p = Path(args.output)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(woven, indent=2), encoding="utf-8")
        if args.report_json:
            rp = Path(args.report_json)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(rep, indent=2), encoding="utf-8")
        if args.pinboard_md:
            pm = Path(args.pinboard_md)
            pm.parent.mkdir(parents=True, exist_ok=True)
            pm.write_text(rep["pinboard_markdown"], encoding="utf-8")
        print(
            f"Wove {args.input} ({rep['schema']}) in {rep['runtime_ms']}ms | "
            f"Health {rep['health_before']['overall']:.1f} -> {rep['health_after']['overall']:.1f} | "
            f"IDs remapped={rep['id_repair']['collided_entries_remapped']} | "
            f"Dupes collapsed={rep['id_repair']['exact_duplicates_collapsed']} | "
            f"+{rep['graph']['supports_added']} supports, +{rep['graph']['contradicts_added']} contradicts | "
            f"Drift={len(rep['entity_drift']['findings'])}, Lookalikes={len(rep['entity_drift']['lookalike_warnings'])}, "
            f"Conflicts={len(rep['value_conflicts'])}, Pinned={len(rep['pinboard']['pinned_items'])}"
        )
        return 0

    if args.cmd == "pinboard":
        data, schema = load_blackboard_file(args.input)
        _, rep = weave_blackboard(data, WeaveOptions(pinboard_budget=args.budget), schema)
        print(rep["pinboard_markdown"])
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
