"""Pass 1: Entry ID collision repair and source-preserving exact deduplication."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from .models import CanonicalEntry

_ID_NUM_RE = re.compile(r"^e(\d+)$")


@dataclass
class IDRepairReport:
    total_entries_before: int = 0
    unique_ids_before: int = 0
    duplicate_id_keys: int = 0
    collided_entries_remapped: int = 0
    sample_remaps: list[dict[str, str]] = field(default_factory=list)
    exact_duplicates_collapsed: int = 0
    sources_merged: int = 0
    total_entries_after: int = 0
    dangling_refs_before: int = 0
    dangling_refs_after: int = 0
    max_numeric_id_after: int = 0


def _max_numeric_entry_id(entries: list[CanonicalEntry]) -> int:
    highest = 0
    for e in entries:
        m = _ID_NUM_RE.match(e.id)
        if m:
            highest = max(highest, int(m.group(1)))
    return highest


def _count_dangling(entries: list[CanonicalEntry]) -> int:
    ids = {e.id for e in entries}
    dangling = 0
    for e in entries:
        for ref in e.supports + e.contradicts + e.supersedes:
            if ref not in ids:
                dangling += 1
    return dangling


def repair_ids_and_deduplicate(
    entries: list[CanonicalEntry],
    *,
    deduplicate: bool = True,
) -> tuple[list[CanonicalEntry], IDRepairReport]:
    """Guarantee globally unique entry IDs and collapse exact duplicate claims.

    When duplicate IDs exist (a real bug observed in 4/6 published Harvey LAB
    snapshots caused by `_ensure_unique_id` capping retries at 100 after counter
    reset), the first occurrence keeps its original ID and every subsequent
    collision receives a fresh sequential ID past `max(numeric_id)`, recording
    the original in `raw["metadata"]["legacy_id"]` (or `raw["legacy_id"]`).
    """
    report = IDRepairReport(
        total_entries_before=len(entries),
        unique_ids_before=len({e.id for e in entries}),
        dangling_refs_before=_count_dangling(entries),
    )

    counts = Counter(e.id for e in entries)
    report.duplicate_id_keys = sum(1 for v in counts.values() if v > 1)

    next_num = max(_max_numeric_entry_id(entries), len(entries)) + 1
    seen_ids: set[str] = set()
    for e in entries:
        if e.id in seen_ids:
            old_id = e.id
            new_id = f"e{next_num}"
            next_num += 1
            while new_id in seen_ids:
                new_id = f"e{next_num}"
                next_num += 1
            e.id = new_id
            e.raw["id"] = new_id
            e.raw["weaver_legacy_id"] = old_id
            report.collided_entries_remapped += 1
            if len(report.sample_remaps) < 12:
                report.sample_remaps.append(
                    {
                        "old_id": old_id,
                        "new_id": new_id,
                        "document": e.document or "(none)",
                        "preview": e.content[:90],
                    }
                )
        seen_ids.add(e.id)

    report.max_numeric_id_after = next_num - 1

    # Collapse exact duplicates while preserving every unique source citation
    if deduplicate:
        groups: dict[tuple[str, str], list[CanonicalEntry]] = defaultdict(list)
        for e in entries:
            norm = re.sub(r"\s+", " ", e.content.strip().lower())
            if len(norm) < 12:
                key = (e.type, f"__unique_{e.id}")
            else:
                key = (e.type, norm)
            groups[key].append(e)

        kept: list[CanonicalEntry] = []
        collapsed_into: dict[str, str] = {}
        for _, grp in groups.items():
            if len(grp) == 1:
                kept.append(grp[0])
                continue
            # Prefer active entry with richest evidence/document attribution
            grp_sorted = sorted(
                grp,
                key=lambda x: (
                    x.status == "active",
                    bool(x.document),
                    len(x.evidence),
                    len(x.supports) + len(x.contradicts),
                    x.confidence,
                ),
                reverse=True,
            )
            canonical = grp_sorted[0]
            existing_docs = {d.strip() for d in canonical.document.split(";") if d.strip()}
            merged_ids: list[str] = []
            for dup in grp_sorted[1:]:
                collapsed_into[dup.id] = canonical.id
                merged_ids.append(dup.id)
                for doc_part in (p.strip() for p in dup.document.split(";") if p.strip()):
                    if doc_part not in existing_docs:
                        existing_docs.add(doc_part)
                        report.sources_merged += 1
                if not canonical.evidence and dup.evidence:
                    canonical.evidence = dup.evidence
                    if isinstance(canonical.raw.get("source"), dict):
                        canonical.raw["source"]["evidence"] = dup.evidence
                canonical.supports = list(dict.fromkeys(canonical.supports + dup.supports))
                canonical.contradicts = list(dict.fromkeys(canonical.contradicts + dup.contradicts))
                canonical.supersedes = list(dict.fromkeys(canonical.supersedes + dup.supersedes))
                canonical.addresses_signals = list(
                    dict.fromkeys(canonical.addresses_signals + dup.addresses_signals)
                )
                canonical.tags = list(dict.fromkeys(canonical.tags + dup.tags))
                report.exact_duplicates_collapsed += 1
            if existing_docs:
                merged_doc = "; ".join(sorted(existing_docs))
                canonical.document = merged_doc
                if isinstance(canonical.raw.get("source"), dict):
                    canonical.raw["source"]["document"] = merged_doc
            canonical.raw["weaver_merged_ids"] = merged_ids
            canonical.raw["weaver_corroboration_count"] = len(existing_docs) or 1
            kept.append(canonical)

        # Preserve original order and rewrite references pointing to collapsed IDs
        kept.sort(key=lambda x: x.idx)
        for e in kept:
            e.supports = [collapsed_into.get(r, r) for r in e.supports if collapsed_into.get(r, r) != e.id]
            e.contradicts = [collapsed_into.get(r, r) for r in e.contradicts if collapsed_into.get(r, r) != e.id]
            e.supersedes = [collapsed_into.get(r, r) for r in e.supersedes if collapsed_into.get(r, r) != e.id]
        result = kept
    else:
        result = entries

    report.total_entries_after = len(result)
    report.dangling_refs_after = _count_dangling(result)
    return result, report


def audit_ids(entries: list[CanonicalEntry]) -> dict[str, Any]:
    counts = Counter(e.id for e in entries)
    dup_keys = sum(1 for v in counts.values() if v > 1)
    collided = sum(v - 1 for v in counts.values() if v > 1)
    norm_seen = {
        (e.type, re.sub(r"\s+", " ", e.content.strip().lower()))
        for e in entries
        if len(e.content.strip()) >= 12
    }
    long_count = sum(1 for e in entries if len(e.content.strip()) >= 12)
    return {
        "total_entries": len(entries),
        "unique_ids": len(counts),
        "duplicate_id_keys": dup_keys,
        "collided_entries": collided,
        "exact_duplicate_content": max(0, long_count - len(norm_seen)),
        "dangling_refs": _count_dangling(entries),
    }
