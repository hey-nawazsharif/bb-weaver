"""Orchestration pipeline & 5-dimension Blackboard Health Score."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from .entity_drift import EntityDriftReport, detect_entity_drift
from .graph_weaver import GraphWeaveReport, weave_graph_and_calibrate
from .id_repair import IDRepairReport, audit_ids, repair_ids_and_deduplicate
from .models import SchemaKind, clone_blackboard, detect_schema, parse_documents, parse_entries
from .survival_pinboard import SurvivalPinboard, build_survival_pinboard
from .value_conflicts import ValueConflict, detect_value_conflicts


@dataclass
class WeaveOptions:
    deduplicate: bool = True
    max_support_edges: int = 250
    max_conflicts: int = 80
    pinboard_budget: int = 35


def _confidence_histogram(entries_confs: list[float]) -> dict[str, int]:
    buckets = {"0.0-0.4": 0, "0.4-0.6": 0, "0.6-0.8": 0, "0.8-0.9": 0, "0.9-1.0": 0}
    for c in entries_confs:
        if c < 0.4:
            buckets["0.0-0.4"] += 1
        elif c < 0.6:
            buckets["0.4-0.6"] += 1
        elif c < 0.8:
            buckets["0.6-0.8"] += 1
        elif c < 0.9:
            buckets["0.8-0.9"] += 1
        else:
            buckets["0.9-1.0"] += 1
    return buckets


def _health_score(
    *,
    total: int,
    collided: int,
    dup_content: int,
    supports: int,
    contradicts: int,
    drift_unflagged: int,
    conflicts_unlinked: int,
    conf_ge_90: int,
    pinned_coverage_ready: bool,
) -> dict[str, Any]:
    if total == 0:
        return {"overall": 0.0, "dimensions": {}}
    # 1. ID Integrity (0-20)
    collision_rate = collided / total
    dup_rate = dup_content / total
    id_integrity = max(0.0, 20.0 * (1.0 - min(1.0, collision_rate * 2.5 + dup_rate * 0.8)))

    # 2. Graph Connectivity (0-20)
    edge_ratio = (supports + contradicts) / max(1, total)
    has_conflict_edges = 5.0 if contradicts > 0 else 0.0
    graph_score = min(20.0, min(15.0, edge_ratio * 35.0) + has_conflict_edges)

    # 3. Entity & Conflict Reconciliation (0-20)
    unreconciled = drift_unflagged + conflicts_unlinked
    reconcile_score = max(0.0, 20.0 - unreconciled * 3.5)

    # 4. Confidence Calibration (0-20)
    flat_ratio = conf_ge_90 / total
    # Reward calibrated distribution where high-conf entries aren't blindly >90%
    if flat_ratio >= 0.90:
        cal_score = max(2.0, 20.0 * (1.0 - (flat_ratio - 0.5) * 1.8))
    elif flat_ratio >= 0.70:
        cal_score = 12.0 + (0.90 - flat_ratio) * 25.0
    else:
        cal_score = 19.0

    # 5. Synthesis Readiness (0-20)
    synth_score = 20.0 if pinned_coverage_ready else max(4.0, 10.0 - unreconciled * 1.5)

    overall = round(id_integrity + graph_score + reconcile_score + cal_score + synth_score, 1)
    return {
        "overall": overall,
        "dimensions": {
            "id_integrity": round(id_integrity, 1),
            "graph_connectivity": round(graph_score, 1),
            "reconciliation": round(reconcile_score, 1),
            "confidence_calibration": round(cal_score, 1),
            "synthesis_readiness": round(synth_score, 1),
        },
    }


def audit_blackboard(data: dict[str, Any], schema: SchemaKind | None = None) -> dict[str, Any]:
    """Read-only diagnostic audit of an Irys or blackboard-mcp state JSON."""
    t0 = time.perf_counter()
    schema = schema or detect_schema(data)
    entries = parse_entries(data, schema)
    docs = parse_documents(data)
    id_stats = audit_ids(entries)
    drift = detect_entity_drift(entries, docs)
    conflicts = detect_value_conflicts(entries)

    sup_edges = sum(len(e.supports) for e in entries)
    con_edges = sum(len(e.contradicts) for e in entries)
    sds_edges = sum(len(e.supersedes) for e in entries)
    confs = [e.confidence for e in entries]
    conf_ge_90 = sum(1 for c in confs if c >= 0.9)

    signals = data.get("signals", [])
    sig_status: dict[str, int] = {}
    for s in signals:
        st = str(s.get("status") or "unknown")
        sig_status[st] = sig_status.get(st, 0) + 1

    health = _health_score(
        total=len(entries),
        collided=id_stats["collided_entries"],
        dup_content=id_stats["exact_duplicate_content"],
        supports=sup_edges,
        contradicts=con_edges,
        drift_unflagged=len(drift.drift_findings),
        conflicts_unlinked=len(conflicts),
        conf_ge_90=conf_ge_90,
        pinned_coverage_ready=False,
    )

    return {
        "schema": schema,
        "runtime_ms": round((time.perf_counter() - t0) * 1000, 1),
        "health": health,
        "ids": id_stats,
        "graph": {
            "supports_edges": sup_edges,
            "contradicts_edges": con_edges,
            "supersedes_edges": sds_edges,
        },
        "confidence": {
            "ge_90_count": conf_ge_90,
            "ge_90_pct": round(100.0 * conf_ge_90 / max(1, len(entries)), 1),
            "histogram": _confidence_histogram(confs),
        },
        "signals": {"total": len(signals), "by_status": sig_status},
        "entity_drift": [f.to_dict() for f in drift.drift_findings],
        "lookalike_warnings": [f.to_dict() for f in drift.lookalike_warnings],
        "value_conflicts": [c.to_dict() for c in conflicts],
    }


def weave_blackboard(
    data: dict[str, Any],
    options: WeaveOptions | None = None,
    schema: SchemaKind | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run all 5 deterministic reconciliation passes and return (woven_data, report)."""
    t0 = time.perf_counter()
    opts = options or WeaveOptions()
    schema = schema or detect_schema(data)
    woven = clone_blackboard(data)
    raw_signals = woven.setdefault("signals", [])
    docs = parse_documents(woven)
    raw_entries = parse_entries(woven, schema)

    # Snapshot BEFORE stats
    before_ids = audit_ids(raw_entries)
    before_confs = [e.confidence for e in raw_entries]
    before_conf_ge_90 = sum(1 for c in before_confs if c >= 0.9)
    before_sup = sum(len(e.supports) for e in raw_entries)
    before_con = sum(len(e.contradicts) for e in raw_entries)
    before_hist = _confidence_histogram(before_confs)

    # Pass 1: ID collision repair + source-preserving exact deduplication
    entries, id_rep = repair_ids_and_deduplicate(raw_entries, deduplicate=opts.deduplicate)
    woven["entries"] = [e.raw for e in entries]
    if schema == "blackboard_mcp":
        woven["next_entry_num"] = id_rep.max_numeric_id_after + 1

    # Pass 2: Entity drift & lookalike separation
    drift_rep: EntityDriftReport = detect_entity_drift(entries, docs)

    # Pass 3: Cross-document numeric / percentage / duration / monetary conflict detection
    conflicts: list[ValueConflict] = detect_value_conflicts(entries, max_conflicts=opts.max_conflicts)

    # Pass 4: Dead-graph resurrection, confidence calibration & reconciliation signals
    graph_rep: GraphWeaveReport = weave_graph_and_calibrate(
        entries,
        raw_signals,
        drift_rep,
        conflicts,
        schema,
        max_support_edges=opts.max_support_edges,
    )

    # Pass 5: Synthesis-Survival Pinboard
    pinboard: SurvivalPinboard = build_survival_pinboard(
        entries, drift_rep, conflicts, budget=opts.pinboard_budget
    )

    after_confs = [e.confidence for e in entries]
    after_hist = _confidence_histogram(after_confs)
    after_ids = audit_ids(entries)

    health_before = _health_score(
        total=before_ids["total_entries"],
        collided=before_ids["collided_entries"],
        dup_content=before_ids["exact_duplicate_content"],
        supports=before_sup,
        contradicts=before_con,
        drift_unflagged=len(drift_rep.drift_findings),
        conflicts_unlinked=len(conflicts),
        conf_ge_90=before_conf_ge_90,
        pinned_coverage_ready=False,
    )
    health_after = _health_score(
        total=after_ids["total_entries"],
        collided=after_ids["collided_entries"],
        dup_content=after_ids["exact_duplicate_content"],
        supports=before_sup + graph_rep.supports_added,
        contradicts=before_con + graph_rep.contradicts_added,
        drift_unflagged=0,
        conflicts_unlinked=0,
        conf_ge_90=graph_rep.conf_ge_90_after,
        pinned_coverage_ready=len(pinboard.pinned_items) > 0,
    )

    woven["weaver_metadata"] = {
        "tool": "bb-weaver",
        "version": "0.1.0",
        "schema": schema,
        "health_before": health_before["overall"],
        "health_after": health_after["overall"],
        "entity_drift_clusters": len(drift_rep.drift_findings),
        "lookalike_warnings": len(drift_rep.lookalike_warnings),
        "value_conflicts": len(conflicts),
        "supports_added": graph_rep.supports_added,
        "contradicts_added": graph_rep.contradicts_added,
        "signals_spawned": graph_rep.signals_spawned,
        "synthesis_pinboard_count": len(pinboard.pinned_items),
    }
    woven["synthesis_survival_contract"] = pinboard.to_dict()

    report: dict[str, Any] = {
        "schema": schema,
        "runtime_ms": round((time.perf_counter() - t0) * 1000, 1),
        "health_before": health_before,
        "health_after": health_after,
        "id_repair": {
            "total_entries_before": id_rep.total_entries_before,
            "unique_ids_before": id_rep.unique_ids_before,
            "duplicate_id_keys": id_rep.duplicate_id_keys,
            "collided_entries_remapped": id_rep.collided_entries_remapped,
            "exact_duplicates_collapsed": id_rep.exact_duplicates_collapsed,
            "sources_merged": id_rep.sources_merged,
            "total_entries_after": id_rep.total_entries_after,
            "dangling_refs_before": id_rep.dangling_refs_before,
            "dangling_refs_after": id_rep.dangling_refs_after,
            "sample_remaps": id_rep.sample_remaps,
        },
        "graph": {
            "supports_before": graph_rep.supports_before,
            "supports_added": graph_rep.supports_added,
            "contradicts_before": graph_rep.contradicts_before,
            "contradicts_added": graph_rep.contradicts_added,
            "supersedes_before": graph_rep.supersedes_before,
            "signals_spawned": graph_rep.signals_spawned,
            "edges_preview": graph_rep.edges,
        },
        "confidence": {
            "ge_90_before_count": graph_rep.conf_ge_90_before,
            "ge_90_before_pct": round(100.0 * graph_rep.conf_ge_90_before / max(1, before_ids["total_entries"]), 1),
            "ge_90_after_count": graph_rep.conf_ge_90_after,
            "ge_90_after_pct": round(100.0 * graph_rep.conf_ge_90_after / max(1, after_ids["total_entries"]), 1),
            "std_before": graph_rep.conf_std_before,
            "std_after": graph_rep.conf_std_after,
            "histogram_before": before_hist,
            "histogram_after": after_hist,
        },
        "entity_drift": {
            "unique_surface_names": drift_rep.unique_surface_names,
            "hard_ids_indexed": drift_rep.hard_ids_indexed,
            "findings": [f.to_dict() for f in drift_rep.drift_findings],
            "lookalike_warnings": [f.to_dict() for f in drift_rep.lookalike_warnings],
        },
        "value_conflicts": [c.to_dict() for c in conflicts],
        "pinboard": pinboard.to_dict(),
        "pinboard_markdown": pinboard.to_markdown(),
    }
    return woven, report
