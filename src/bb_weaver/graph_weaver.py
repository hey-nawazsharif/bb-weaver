"""Pass 4: Resurrect the dead cross-reference graph, calibrate flat confidence, and spawn signals."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from .entity_drift import EntityDriftReport
from .models import CanonicalEntry, SchemaKind, set_entry_refs
from .value_conflicts import ValueConflict

_NUM_SIG_RE = re.compile(r"\$\d[\d,.]*\s*(?:[kKmMbB]|million|billion)?|\b\d+(?:\.\d+)?%|\b\d+\s*(?:days?|months?|years?)\b", re.I)
_CITE_RE = re.compile(
    r"\b(?:UCC\s*§?\s*\d+-\d+(?:\([a-z0-9]+\))?|EU\s+(?:Regulation|Reg\.?)\s+\d+/\d+|EO\s*\d+|RUSSIA-EO\d+|M\.\d{4,6}|OH-\d{4}-\d+|JAFZA-\d{4}-\d+|TL-\d{4}-\d+)\b",
    re.I,
)
_WORD_RE = re.compile(r"[a-z0-9]{4,}")
_COMMON = {
    "that", "this", "with", "from", "have", "been", "were", "will", "would", "could",
    "should", "into", "over", "under", "than", "then", "also", "such", "more", "most",
    "some", "other", "both", "each", "only", "when", "where", "which", "while", "about",
    "after", "before", "between", "through", "during", "their", "there", "these", "those",
    "does", "states", "notes", "document", "section", "clause", "agreement", "filing",
    "entity", "company", "debtor", "seller", "buyer", "beneficiary", "applicant", "proposed",
    "active", "lapsed", "percent", "million", "billion", "thousand", "dollar", "dollars",
}


@dataclass
class GraphWeaveReport:
    supports_before: int = 0
    contradicts_before: int = 0
    supersedes_before: int = 0
    supports_added: int = 0
    contradicts_added: int = 0
    signals_spawned: int = 0
    conf_ge_90_before: int = 0
    conf_ge_90_after: int = 0
    conf_std_before: float = 0.0
    conf_std_after: float = 0.0
    edges: list[dict[str, str]] = field(default_factory=list)
    new_signals: list[dict[str, Any]] = field(default_factory=list)


def _std(vals: list[float]) -> float:
    if len(vals) < 2:
        return 0.0
    mean = sum(vals) / len(vals)
    return (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5


def _signature_tokens(text: str) -> set[str]:
    nums = {m.group(0).lower().replace(",", "").replace(" ", "") for m in _NUM_SIG_RE.finditer(text)}
    cites = {m.group(0).lower().replace(" ", "") for m in _CITE_RE.finditer(text)}
    words = {w for w in _WORD_RE.findall(text.lower()) if w not in _COMMON}
    return nums | cites | words


def weave_graph_and_calibrate(
    entries: list[CanonicalEntry],
    raw_signals: list[dict[str, Any]],
    drift_report: EntityDriftReport,
    value_conflicts: list[ValueConflict],
    schema: SchemaKind,
    *,
    max_support_edges: int = 250,
    max_edges_preview: int = 120,
) -> GraphWeaveReport:
    """Populate supports/contradicts edges, recalibrate confidence, and emit reconciliation signals."""
    by_id = {e.id: e for e in entries}
    report = GraphWeaveReport(
        supports_before=sum(len(e.supports) for e in entries),
        contradicts_before=sum(len(e.contradicts) for e in entries),
        supersedes_before=sum(len(e.supersedes) for e in entries),
        conf_ge_90_before=sum(1 for e in entries if e.confidence >= 0.9),
        conf_std_before=round(_std([e.confidence for e in entries]), 4),
    )

    corroborated_ids: set[str] = set()
    disputed_ids: set[str] = set()
    drift_ids: set[str] = set()

    # 1. Wire `contradicts` edges from cross-document value conflicts
    for vc in value_conflicts:
        ea, eb = by_id.get(vc.entry_a), by_id.get(vc.entry_b)
        if not ea or not eb:
            continue
        if eb.id not in ea.contradicts:
            ea.contradicts.append(eb.id)
            report.contradicts_added += 1
        if ea.id not in eb.contradicts:
            eb.contradicts.append(ea.id)
            report.contradicts_added += 1
        disputed_ids.add(ea.id)
        disputed_ids.add(eb.id)
        if len(report.edges) < max_edges_preview:
            report.edges.append(
                {
                    "source": ea.id,
                    "target": eb.id,
                    "kind": "contradicts",
                    "label": f"{vc.slot}: {vc.value_a} vs {vc.value_b}",
                }
            )

    # 2. Wire `contradicts` edges across entity-drift variant pairs (one rep per doc variant)
    for finding in drift_report.drift_findings:
        variant_keys = list(finding.entry_ids_by_variant.keys())
        if len(variant_keys) < 2:
            continue
        canonical_name = variant_keys[0]
        canon_ids = finding.entry_ids_by_variant[canonical_name]
        if not canon_ids:
            continue
        rep_a = by_id.get(canon_ids[0])
        if not rep_a:
            continue
        for other_var in variant_keys[1:]:
            other_ids = finding.entry_ids_by_variant[other_var]
            for eid in other_ids:
                drift_ids.add(eid)
            for eid in canon_ids:
                drift_ids.add(eid)
            if not other_ids:
                continue
            rep_b = by_id.get(other_ids[0])
            if not rep_b or rep_b.id == rep_a.id:
                continue
            if rep_b.id not in rep_a.contradicts:
                rep_a.contradicts.append(rep_b.id)
                report.contradicts_added += 1
            if rep_a.id not in rep_b.contradicts:
                rep_b.contradicts.append(rep_a.id)
                report.contradicts_added += 1
            if len(report.edges) < max_edges_preview:
                report.edges.append(
                    {
                        "source": rep_a.id,
                        "target": rep_b.id,
                        "kind": "entity_drift",
                        "label": f"{canonical_name} vs {other_var}",
                    }
                )

    # 3. Wire cross-document `supports` edges where two active entries corroborate the same exact
    #    fact/citation + numbers across different documents (uses inverted index for O(n) speed).
    inv_index: dict[str, list[CanonicalEntry]] = defaultdict(list)
    entry_tokens: dict[str, set[str]] = {}
    entry_anchors: dict[str, set[str]] = {}

    for e in entries:
        if e.type in {"strategy", "gap"} or not e.document:
            continue
        toks = _signature_tokens(e.content)
        if len(toks) < 4:
            continue
        entry_tokens[e.id] = toks
        # Index on rarer numeric/citation tokens first
        cites = {m.group(0).lower().replace(" ", "") for m in _CITE_RE.finditer(e.content)}
        nums = {m.group(0).lower().replace(",", "").replace(" ", "") for m in _NUM_SIG_RE.finditer(e.content)}
        anchors = cites | nums
        if not anchors:
            continue
        entry_anchors[e.id] = anchors
        for a in anchors:
            if len(inv_index[a]) < 35:  # cap ultra-common tokens
                inv_index[a].append(e)

    seen_sup: set[tuple[str, str]] = set()
    sup_added_pairs = 0
    for anchor, bucket in inv_index.items():
        if len(bucket) < 2 or sup_added_pairs >= max_support_edges:
            continue
        for i in range(len(bucket)):
            if sup_added_pairs >= max_support_edges:
                break
            ea = bucket[i]
            da = ea.document.split(";")[0].strip()
            ta = entry_tokens[ea.id]
            for j in range(i + 1, len(bucket)):
                eb = bucket[j]
                db = eb.document.split(";")[0].strip()
                if da == db:
                    continue
                pair = tuple(sorted((ea.id, eb.id)))
                if pair in seen_sup:
                    continue
                if eb.id in ea.contradicts or ea.id in eb.contradicts:
                    continue
                tb = entry_tokens[eb.id]
                union_sz = len(ta | tb)
                if union_sz == 0:
                    continue
                jaccard = len(ta & tb) / union_sz
                # High overlap across distinct docs = independent corroboration
                if jaccard >= 0.42 and len(ta & tb) >= 5:
                    seen_sup.add(pair)
                    if eb.id not in ea.supports:
                        ea.supports.append(eb.id)
                        report.supports_added += 1
                    if ea.id not in eb.supports:
                        eb.supports.append(ea.id)
                        report.supports_added += 1
                    corroborated_ids.add(ea.id)
                    corroborated_ids.add(eb.id)
                    sup_added_pairs += 1
                    if len(report.edges) < max_edges_preview:
                        report.edges.append(
                            {
                                "source": ea.id,
                                "target": eb.id,
                                "kind": "supports",
                                "label": f"corroborated ({anchor}, j={jaccard:.2f})",
                            }
                        )
                    if sup_added_pairs >= max_support_edges:
                        break

    # 4. Calibrate flat LLM confidence (fixes the 97%+ >= 0.9 collapse found in FAILURE_ANALYSIS §170)
    #    Evidence-based scoring:
    #      - Multi-doc corroborated & uncontested -> 0.88 - 0.97
    #      - Single-doc grounded with evidence quote -> 0.74 - 0.82
    #      - Single-doc observation without evidence quote -> 0.62 - 0.70
    #      - No source document (derived/unanchored) -> 0.48 - 0.58
    #      - Entity-drift variant -> capped at <= 0.58 until reconciled
    #      - Contradicted / value-conflict entry -> capped at <= 0.45 and tagged disputed
    for e in entries:
        doc_count = len({p.strip() for p in e.document.split(";") if p.strip()}) if e.document else 0
        merged_corr = int(e.raw.get("weaver_corroboration_count") or 1)
        effective_docs = max(doc_count, merged_corr)
        has_support = len(e.supports) > 0 or e.id in corroborated_ids
        has_evidence = len(e.evidence.strip()) >= 15

        if e.type == "gap":
            new_conf = 0.55 if effective_docs >= 1 else 0.42
        elif e.id in disputed_ids:
            new_conf = min(0.45, max(0.28, e.confidence - 0.50))
            if e.status == "active":
                e.status = "disputed"
                e.raw["status"] = "disputed"
        elif e.id in drift_ids:
            new_conf = min(0.62, max(0.46, e.confidence - 0.34))
        elif e.type == "strategy":
            new_conf = 0.76
        elif effective_docs >= 2 or has_support:
            boost = 0.04 if len(e.supports) >= 2 else 0.0
            new_conf = min(0.97, 0.89 + boost + (0.03 if has_evidence else 0.0))
        elif effective_docs == 1 and has_evidence:
            new_conf = 0.79
        elif effective_docs == 1:
            new_conf = 0.68
        else:
            new_conf = 0.52

        e.raw["weaver_original_confidence"] = round(e.confidence, 3)
        e.confidence = round(new_conf, 3)
        e.raw["confidence"] = e.confidence
        # Persist woven edges into native schema keys
        set_entry_refs(e.raw, schema, "supports", e.supports)
        set_entry_refs(e.raw, schema, "contradicts", e.contradicts)
        set_entry_refs(e.raw, schema, "supersedes", e.supersedes)

    report.conf_ge_90_after = sum(1 for e in entries if e.confidence >= 0.9)
    report.conf_std_after = round(_std([e.confidence for e in entries]), 4)

    # 5. Spawn actionable reconciliation signals (next sequential ID)
    existing_sig_nums = []
    for s in raw_signals:
        m = re.match(r"^s(\d+)$", str(s.get("id", "")))
        if m:
            existing_sig_nums.append(int(m.group(1)))
    next_sig = max(existing_sig_nums, default=len(raw_signals)) + 1

    for finding in drift_report.drift_findings:
        sig = {
            "id": f"s{next_sig}",
            "type": "entity_drift_review",
            "content": f"[Entity Drift] {finding.explanation}. {finding.legal_note}",
            "origin_entry": next(iter(finding.entry_ids_by_variant.values()), ["weaver"])[0] if any(finding.entry_ids_by_variant.values()) else "weaver",
            "priority": "critical" if finding.severity == "critical" else "high",
            "status": "open",
            "addressed_by": None,
            "source": "bb-weaver",
        }
        next_sig += 1
        raw_signals.append(sig)
        report.new_signals.append(sig)
        report.signals_spawned += 1

    for vc in value_conflicts[:25]:
        sig = {
            "id": f"s{next_sig}",
            "type": "contradiction_resolution",
            "content": f"[Value Conflict] {vc.explanation}",
            "origin_entry": vc.entry_a,
            "priority": "critical" if vc.severity == "critical" else "high",
            "status": "open",
            "addressed_by": None,
            "source": "bb-weaver",
        }
        next_sig += 1
        raw_signals.append(sig)
        report.new_signals.append(sig)
        report.signals_spawned += 1

    return report
