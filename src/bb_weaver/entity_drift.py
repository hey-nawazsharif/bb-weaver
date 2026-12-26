"""Pass 2: Legal/named entity extraction, hard-ID linking, drift clustering & lookalike separation."""

from __future__ import annotations

import difflib
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any

from .models import CanonicalDocument, CanonicalEntry

# Legal entity suffixes ordered longest-first
_LEGAL_SUFFIXES = [
    r"Pvt\.?\s+Ltd\.?",
    r"Pty\.?\s+Ltd\.?",
    r"S\.?A\.?R\.?L\.?",
    r"L\.?L\.?P\.?",
    r"L\.?L\.?C\.?",
    r"L\.?P\.?",
    r"P\.?J\.?S\.?C\.?",
    r"F\.?Z\.?E\.?",
    r"F\.?Z\.?C\.?",
    r"Inc\.?",
    r"Incorporated",
    r"Corp\.?",
    r"Corporation",
    r"Co\.?,?\s+Ltd\.?",
    r"Co\.?",
    r"Company",
    r"Ltd\.?",
    r"Limited",
    r"GmbH",
    r"B\.?V\.?",
    r"N\.?V\.?",
    r"A\.?G\.?",
    r"S\.?A\.?",
    r"PLC",
    r"P\.?L\.?C\.?",
]
_SUFFIX_ALT = "|".join(_LEGAL_SUFFIXES)

# Require an explicit capitalized entity name ending in a legal suffix
_LEGAL_ENTITY_RE = re.compile(
    rf"\b([A-Z][A-Za-z0-9&'\-]*(?:[ \t]+(?:of|and|&|the|de|la|[A-Z][A-Za-z0-9&'\-]*)){{1,6}}?,?[ \t]+(?:{_SUFFIX_ALT}))(?=\b|[,.;:)\]])",
)

# Also capture well-known bank/fund names that may omit suffix when stripped in filings
_STRIP_SUFFIX_RE = re.compile(rf",?\s+(?:{_SUFFIX_ALT})\.?$", re.IGNORECASE)
_TRAILING_CLAUSE_STOP = {
    "the", "and", "of", "for", "with", "from", "by", "at", "in", "on", "to", "a", "an",
    "is", "are", "was", "were", "has", "have", "had", "that", "which", "against", "under",
    "active", "lapsed", "filing", "beneficiary", "seller", "buyer", "debtor", "applicant",
    "entity", "company", "agreement", "credit", "bank", "trust", "fund", "group",
}

# Hard identifiers that unambiguously anchor a legal entity across filings
_HARD_ID_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ein", re.compile(r"\b(?:EIN|Tax\s*ID(?:/EIN)?)\s*[:#]?\s*(\d{2}-\d{7})\b", re.I)),
    ("jafza_license", re.compile(r"\b(JAFZA-\d{4}-\d{4,6})\b", re.I)),
    ("org_id", re.compile(r"\b(?:Organizational\s+ID(?:\s+Number)?|Org\.?\s*ID|Charter\s*No\.?)\s*[:#]?\s*([A-Z0-9\-]{5,15})\b", re.I)),
    ("rcs", re.compile(r"\bRCS\s+[A-Za-z]+\s+No\.?\s*([A-Z0-9\-]{4,15})\b", re.I)),
    ("lei", re.compile(r"\bLEI\s*[:#]?\s*([A-Z0-9]{20})\b", re.I)),
    ("swift", re.compile(r"\bSWIFT\s*[:#]?\s*([A-Z]{4}[A-Z]{2}[A-Z0-9]{2}(?:[A-Z0-9]{3})?)\b")),
    ("plot_addr", re.compile(r"\b(Plot\s+[A-Z0-9\-]{2,12})\b", re.I)),
]

# Known safe abbreviations inside company names (prevent false merges on unrelated words)
_ABBREV_STEMS = {
    "petrochem": "petrochemical",
    "intl": "international",
    "natl": "national",
    "ind": "industrial",
    "inds": "industries",
    "mfg": "manufacturing",
    "mgmt": "management",
    "svcs": "services",
    "tech": "technologies",
    "equip": "equipment",
    "fin": "financial",
    "assoc": "associates",
    "hldgs": "holdings",
    "comm": "commercial",
    "chem": "chemical",
    "sys": "systems",
    "soln": "solutions",
    "solns": "solutions",
    "ent": "enterprises",
    "grp": "group",
}

# Substantive word pairs that distinguish legally DIFFERENT lookalike entities
_CONTRASTIVE_TOKENS = {
    ("solutions", "services"),
    ("services", "systems"),
    ("capital", "credit"),
    ("holdings", "ventures"),
    ("partners", "associates"),
    ("trading", "shipping"),
    ("global", "national"),
    ("north", "south"),
    ("east", "west"),
    ("first", "second"),
    ("bank", "trust"),
    ("insurance", "assurance"),
    ("petrochemical", "petroleum"),
    ("petrochem", "petroleum"),
}


@dataclass
class EntityDriftFinding:
    cluster_id: str
    kind: str  # "legal_suffix_drift" | "abbreviation_drift" | "lookalike_warning"
    canonical_name: str
    variants: list[str]
    documents_by_variant: dict[str, list[str]]
    entry_ids_by_variant: dict[str, list[str]]
    shared_identifiers: list[str]
    similarity: float
    severity: str  # "critical" | "high" | "medium"
    explanation: str
    legal_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "kind": self.kind,
            "canonical_name": self.canonical_name,
            "variants": self.variants,
            "documents_by_variant": self.documents_by_variant,
            "entry_ids_by_variant": {k: v[:10] for k, v in self.entry_ids_by_variant.items()},
            "entry_counts": {k: len(v) for k, v in self.entry_ids_by_variant.items()},
            "shared_identifiers": self.shared_identifiers,
            "similarity": round(self.similarity, 3),
            "severity": self.severity,
            "explanation": self.explanation,
            "legal_note": self.legal_note,
        }


@dataclass
class EntityDriftReport:
    unique_surface_names: int = 0
    drift_findings: list[EntityDriftFinding] = field(default_factory=list)
    lookalike_warnings: list[EntityDriftFinding] = field(default_factory=list)
    hard_ids_indexed: int = 0


def _clean_entity_name(raw: str) -> str:
    name = re.sub(r"\s+", " ", raw.strip(" ,.;:()[]{}\"'"))
    # Trim leading noise words like "Seller ", "Debtor ", "Beneficiary "
    words = name.split()
    while words and words[0].lower() in {
        "the", "of", "for", "and", "against", "between", "from", "by", "at", "in", "with",
        "debtor", "seller", "buyer", "beneficiary", "applicant", "entity", "filing", "lender",
        "borrower", "against", "is", "as", "to", "that", "while", "both", "naming", "held",
        "on", "or", "an", "a", "its", "their", "our", "via", "into",
    }:
        words.pop(0)
    if len(words) < 2:
        return ""
    # Reject generic trailing words or garbage phrases
    if len(words) > 7 or words[0][0].islower():
        return ""
    if any(ch in name for ch in ("\n", "|", "/", "\\", "?", "!")):
        return ""
    cleaned = " ".join(words)
    # Remove single-letter junk like "A Inc."
    if len(re.sub(r"[^A-Za-z]", "", _strip_suffix(cleaned))) < 4:
        return ""
    return cleaned


def _strip_suffix(name: str) -> str:
    out = name.strip(" ,.")
    while True:
        new_out = _STRIP_SUFFIX_RE.sub("", out).strip(" ,.")
        if new_out == out:
            break
        out = new_out
    return out


def _core_tokens(name: str, expand_abbrev: bool = False) -> list[str]:
    stem = _strip_suffix(name).lower()
    toks = [t for t in re.findall(r"[a-z0-9]+", stem) if t not in {"the", "and", "of", "for", "a", "an"}]
    if expand_abbrev:
        toks = [_ABBREV_STEMS.get(t, t) for t in toks]
    return toks


def _extract_hard_ids(text: str) -> set[str]:
    found: set[str] = set()
    for label, pat in _HARD_ID_PATTERNS:
        for m in pat.finditer(text):
            val = m.group(1).strip().upper()
            if val:
                found.add(f"{label}:{val}")
    return found


def _has_contrastive_diff(toks_a: list[str], toks_b: list[str]) -> tuple[str, str] | None:
    sa, sb = set(toks_a), set(toks_b)
    only_a = sa - sb
    only_b = sb - sa
    if not only_a or not only_b:
        return None
    for x, y in _CONTRASTIVE_TOKENS:
        if (x in only_a and y in only_b) or (y in only_a and x in only_b):
            return (x if x in only_a else y, y if y in only_b else x)
    return None


def _is_prefix_abbreviation(a: str, b: str) -> bool:
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) < 4 or len(short) >= len(long_):
        return False
    return long_.startswith(short) and (len(short) / len(long_)) >= 0.52


def _same_entity_relation(
    name_a: str,
    name_b: str,
    ids_a: set[str],
    ids_b: set[str],
) -> tuple[str | None, float, list[str]]:
    """Classify relationship between two entity surface names.

    Returns (kind, similarity, shared_ids):
    - "legal_suffix_drift": identical core stem, differing legal suffix (or omitted Inc./LLC)
    - "abbreviation_drift": clear abbreviation/typo drift on same entity (e.g. Petrochem vs Petrochemical)
    - "lookalike_warning": visually similar name with contrastive token & NO shared hard ID
    - None: unrelated or identical
    """
    if name_a.lower() == name_b.lower():
        return None, 1.0, []

    core_a = _core_tokens(name_a, expand_abbrev=False)
    core_b = _core_tokens(name_b, expand_abbrev=False)
    if not core_a or not core_b:
        return None, 0.0, []

    # Exact core match after stripping legal suffix (e.g., "Foo, Inc." vs "Foo")
    norm_a = " ".join(core_a)
    norm_b = " ".join(core_b)
    # Ignore pure casing/punctuation variance (e.g. "Foo, Inc." vs "Foo Inc")
    punct_a = re.sub(r"[^a-z0-9]+", " ", name_a.lower()).strip()
    punct_b = re.sub(r"[^a-z0-9]+", " ", name_b.lower()).strip()
    if punct_a == punct_b:
        return None, 1.0, []

    # Compute hard ID overlap (ignore generic plot addresses alone if names totally differ)
    shared_ids = sorted(ids_a & ids_b)
    strong_shared = [s for s in shared_ids if not s.startswith("plot_addr:")]

    if norm_a == norm_b:
        # Different legal suffix or dropped suffix (e.g. "Pinnacle Industrial Solutions, Inc." vs "Pinnacle Industrial Solutions")
        return "legal_suffix_drift", 1.0, shared_ids

    # Check contrastive business word (Solutions vs Services, Petrochemical vs Petroleum)
    contrast = _has_contrastive_diff(core_a, core_b)
    sim = difflib.SequenceMatcher(None, norm_a, norm_b).ratio()

    # Check token-by-token abbreviation equivalence (Petrochem <-> Petrochemical)
    exp_a = _core_tokens(name_a, expand_abbrev=True)
    exp_b = _core_tokens(name_b, expand_abbrev=True)

    # First check same token count with abbreviation/typo match on at most 1 token
    if len(core_a) == len(core_b) and len(core_a) >= 2:
        diffs = [(x, y) for x, y in zip(core_a, core_b) if x != y]
        if len(diffs) == 1:
            t1, t2 = diffs[0]
            e1, e2 = _ABBREV_STEMS.get(t1, t1), _ABBREV_STEMS.get(t2, t2)
            # If they share a strong hard ID (EIN/JAFZA/OrgID), or expand to the same token,
            # or one is a clear prefix abbreviation (excluding contrastive pairs like petrochemical/petroleum)
            if (e1 == e2 or _is_prefix_abbreviation(t1, t2)) and not contrast:
                return "abbreviation_drift", sim, shared_ids
            if contrast and not strong_shared:
                return "lookalike_warning", sim, []
            if strong_shared:
                return "abbreviation_drift", sim, shared_ids
            # Very close single-token edit distance (e.g. 1-2 char typo) without contrastive diff
            if len(t1) >= 6 and len(t2) >= 6 and difflib.SequenceMatcher(None, t1, t2).ratio() >= 0.84:
                return "abbreviation_drift", sim, shared_ids

    # Expanded full core match
    if " ".join(exp_a) == " ".join(exp_b) and not contrast:
        return "abbreviation_drift", max(sim, 0.9), shared_ids

    # Distinct high-similarity lookalike warning (e.g. Zenith Petrochemical vs Zenith Petroleum)
    if sim >= 0.78 and contrast and not strong_shared:
        # Must share the leading brand/anchor token to avoid noisy generic matches
        if core_a[0] == core_b[0] and len(core_a[0]) >= 5:
            return "lookalike_warning", sim, []

    # Shared strong hard identifier across materially different strings
    if strong_shared and core_a[0] == core_b[0] and len(core_a[0]) >= 5:
        return "abbreviation_drift", sim, shared_ids

    return None, sim, shared_ids


def detect_entity_drift(
    entries: list[CanonicalEntry],
    documents: list[CanonicalDocument],
) -> EntityDriftReport:
    """Detect legal-name drift, dropped suffixes, and near-lookalike traps across a blackboard."""
    report = EntityDriftReport()

    docs_by_name: dict[str, set[str]] = defaultdict(set)
    entries_by_name: dict[str, list[str]] = defaultdict(list)
    entry_ids_set_by_name: dict[str, set[str]] = defaultdict(set)
    hard_ids_by_name: dict[str, set[str]] = defaultdict(set)
    display_counts: dict[str, Counter[str]] = defaultdict(Counter)

    # 1. Seed from document structural_profile.key_entities (Irys already extracts these!)
    for doc in documents:
        for ent in doc.key_entities:
            cleaned = _clean_entity_name(ent)
            if not cleaned or not _LEGAL_SUFFIX_RE_MATCH(cleaned):
                continue
            key = cleaned.lower()
            display_counts[key][cleaned] += 2
            if doc.name:
                docs_by_name[key].add(doc.name)

    # 2. Extract suffixed legal entities and hard identifiers from all entry texts
    all_hard_ids = 0
    suffixed_cores: dict[str, str] = {}
    for e in entries:
        text = e.full_text
        if not text:
            continue
        ent_hard_ids = _extract_hard_ids(text)
        all_hard_ids += len(ent_hard_ids)
        doc_parts = [p.strip() for p in e.document.split(";") if p.strip()]

        found_in_entry: set[str] = set()
        for m in _LEGAL_ENTITY_RE.finditer(text):
            cleaned = _clean_entity_name(m.group(1))
            if not cleaned:
                continue
            key = cleaned.lower()
            display_counts[key][cleaned] += 1
            for dp in doc_parts:
                docs_by_name[key].add(dp)
            if e.id not in entry_ids_set_by_name[key]:
                entry_ids_set_by_name[key].add(e.id)
                entries_by_name[key].append(e.id)
            found_in_entry.add(key)
            stem = " ".join(_core_tokens(cleaned))
            if len(stem.split()) >= 2:
                suffixed_cores[stem] = key

        # Attach hard IDs ONLY when an entry mentions a single unambiguous legal entity
        # (prevents cross-contaminating two entities mentioned in the same sentence)
        if len(found_in_entry) == 1 and ent_hard_ids:
            only_key = next(iter(found_in_entry))
            hard_ids_by_name[only_key].update(ent_hard_ids)

    # 3. Also catch suffix-DROPPED mentions of known multi-word legal entities
    #    e.g. "Pinnacle Industrial Solutions" when "Pinnacle Industrial Solutions, Inc." exists!
    known_stems = sorted(
        [(stem, full_key) for stem, full_key in suffixed_cores.items() if len(stem.split()) >= 2 and len(stem) >= 12],
        key=lambda x: len(x[0]),
        reverse=True,
    )
    stem_patterns = [
        (
            stem,
            full_key,
            re.compile(
                rf"\b({re.escape(stem)})\b(?!,?\s*(?:{_SUFFIX_ALT})\b)",
                re.IGNORECASE,
            ),
        )
        for stem, full_key in known_stems
    ]
    for e in entries:
        text = e.full_text
        if not text:
            continue
        ent_hard_ids = _extract_hard_ids(text)
        doc_parts = [p.strip() for p in e.document.split(";") if p.strip()]
        for stem, full_key, pat in stem_patterns:
            m = pat.search(text)
            if not m:
                continue
            surface = m.group(1)
            # Only treat as a real entity mention if capitalized (not generic lowercase prose)
            if surface[0].islower():
                continue
            # Ensure it isn't actually followed by part of a longer word like "Services" or "Industries"
            after = text[m.end() : m.end() + 20]
            if re.match(r"^[ \t]+[A-Z][a-z]+", after):
                next_word = re.match(r"^[ \t]+([A-Za-z]+)", after)
                if next_word and next_word.group(1).lower() in {
                    "industries", "holdings", "group", "services", "partners", "capital",
                    "trading", "logistics", "bank", "credit", "finance", "ventures", "fund",
                    "trust", "solutions", "systems", "technologies", "equipment", "international",
                }:
                    continue
            # Check if this exact entry ALSO mentions the full suffixed form — if so, don't duplicate
            key = surface.lower()
            if key == full_key:
                continue
            # Record suffix-dropped variant
            display_counts[key][surface] += 1
            for dp in doc_parts:
                docs_by_name[key].add(dp)
            if e.id not in entry_ids_set_by_name[key]:
                entry_ids_set_by_name[key].add(e.id)
                entries_by_name[key].append(e.id)
            if ent_hard_ids:
                # Only attach if the entry doesn't mention the full suffixed form
                if full_key not in text.lower():
                    hard_ids_by_name[key].update(ent_hard_ids)

    # Filter out spurious names that have neither document grounding nor >=1 entry
    candidate_keys = [
        k for k in sorted(display_counts.keys())
        if len(entries_by_name[k]) >= 1 or len(docs_by_name[k]) >= 1
    ]
    report.unique_surface_names = len(candidate_keys)
    report.hard_ids_indexed = all_hard_ids

    # Build display name map (most common exact capitalization)
    display_name = {k: display_counts[k].most_common(1)[0][0] for k in candidate_keys}

    # 4. Pairwise comparison + union-find for drift clusters
    parent = {k: k for k in candidate_keys}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    pair_meta: dict[tuple[str, str], tuple[str, float, list[str]]] = {}
    lookalike_pairs: list[tuple[str, str, float]] = []

    for i in range(len(candidate_keys)):
        ka = candidate_keys[i]
        na = display_name[ka]
        for j in range(i + 1, len(candidate_keys)):
            kb = candidate_keys[j]
            nb = display_name[kb]
            kind, sim, shared = _same_entity_relation(
                na, nb, hard_ids_by_name[ka], hard_ids_by_name[kb]
            )
            if kind in ("legal_suffix_drift", "abbreviation_drift"):
                # Require at least one variant to appear in actual entries (not isolated unused doc tag)
                if len(entries_by_name[ka]) + len(entries_by_name[kb]) < 2:
                    continue
                union(ka, kb)
                pair_meta[(ka, kb)] = (kind, sim, shared)
            elif kind == "lookalike_warning":
                if entries_by_name[ka] and entries_by_name[kb]:
                    lookalike_pairs.append((ka, kb, sim))

    # 5. Materialize drift clusters
    clusters: dict[str, list[str]] = defaultdict(list)
    for k in candidate_keys:
        clusters[find(k)].append(k)

    cluster_idx = 0
    for _, members in sorted(clusters.items(), key=lambda x: len(x[1]), reverse=True):
        if len(members) < 2:
            continue
        cluster_idx += 1
        # Choose canonical name: prefer suffixed + highest occurrence count
        members_sorted = sorted(
            members,
            key=lambda k: (
                bool(_LEGAL_SUFFIX_RE_MATCH(display_name[k])),
                len(entries_by_name[k]),
                len(display_name[k]),
            ),
            reverse=True,
        )
        canonical = display_name[members_sorted[0]]
        variants = [display_name[k] for k in members_sorted]
        kinds_seen = set()
        shared_all: set[str] = set()
        min_sim = 1.0
        for i in range(len(members_sorted)):
            for j in range(i + 1, len(members_sorted)):
                a, b = sorted((members_sorted[i], members_sorted[j]))
                if (a, b) in pair_meta:
                    kd, sm, sh = pair_meta[(a, b)]
                    kinds_seen.add(kd)
                    shared_all.update(sh)
                    min_sim = min(min_sim, sm)

        kind = "abbreviation_drift" if "abbreviation_drift" in kinds_seen else "legal_suffix_drift"
        # Filter noise: for legal_suffix_drift, require at least one variant to actually drop/alter suffix across docs
        all_docs = set()
        for k in members_sorted:
            all_docs.update(docs_by_name[k])
        if kind == "legal_suffix_drift" and len(all_docs) < 2 and not shared_all:
            continue

        docs_map = {display_name[k]: sorted(docs_by_name[k]) for k in members_sorted}
        eids_map = {display_name[k]: list(entries_by_name[k]) for k in members_sorted}
        strong_shared = [s for s in sorted(shared_all) if not s.startswith("plot_addr:")]

        if strong_shared:
            severity = "critical"
        elif kind == "abbreviation_drift" or len(all_docs) >= 2:
            severity = "high"
        else:
            severity = "medium"

        id_note = f" (anchored by shared IDs: {', '.join(sorted(shared_all))})" if shared_all else ""
        explanation = (
            f"Entity name variance detected across {len(all_docs)} document(s): "
            + " vs ".join(f"'{v}' ({len(eids_map[v])} entries)" for v in variants)
            + id_note
        )
        legal_note = (
            "Verify filing/search-logic validity (e.g., UCC §9-506(c) standard search logic for omitted legal suffix) "
            "and confirm sanctions/KYC screening covers all name variants."
            if kind == "legal_suffix_drift"
            else "Cross-document beneficiary/counterparty spelling mismatch: verify LC, invoice, KYC, and screening hits align on the exact legal name."
        )
        report.drift_findings.append(
            EntityDriftFinding(
                cluster_id=f"ed_{cluster_idx:03d}",
                kind=kind,
                canonical_name=canonical,
                variants=variants,
                documents_by_variant=docs_map,
                entry_ids_by_variant=eids_map,
                shared_identifiers=sorted(shared_all),
                similarity=min_sim,
                severity=severity,
                explanation=explanation,
                legal_note=legal_note,
            )
        )

    # 6. Materialize lookalike warnings (do NOT merge — warn analysts!)
    look_idx = 0
    seen_look: set[tuple[str, str]] = set()
    for ka, kb, sim in sorted(lookalike_pairs, key=lambda x: x[2], reverse=True):
        canon_pair = tuple(sorted((ka, kb)))
        if canon_pair in seen_look:
            continue
        seen_look.add(canon_pair)
        look_idx += 1
        na, nb = display_name[ka], display_name[kb]
        report.lookalike_warnings.append(
            EntityDriftFinding(
                cluster_id=f"lk_{look_idx:03d}",
                kind="lookalike_warning",
                canonical_name=f"{na} ≠ {nb}",
                variants=[na, nb],
                documents_by_variant={na: sorted(docs_by_name[ka]), nb: sorted(docs_by_name[kb])},
                entry_ids_by_variant={na: list(entries_by_name[ka]), nb: list(entries_by_name[kb])},
                shared_identifiers=[],
                similarity=sim,
                severity="high",
                explanation=(
                    f"High-similarity lookalike pair kept SEPARATE (no shared hard ID): "
                    f"'{na}' ({len(entries_by_name[ka])} entries) vs '{nb}' ({len(entries_by_name[kb])} entries)."
                ),
                legal_note="Potential false-positive screening hit or distinct third-party debtor — do NOT merge without EIN/Org ID/License confirmation.",
            )
        )

    # Sort critical first, then entry coverage
    sev_order = {"critical": 0, "high": 1, "medium": 2}
    report.drift_findings.sort(
        key=lambda f: (sev_order.get(f.severity, 9), -sum(len(v) for v in f.entry_ids_by_variant.values()))
    )
    return report


def _LEGAL_SUFFIX_RE_MATCH(name: str) -> bool:
    return bool(_STRIP_SUFFIX_RE.search(name.strip(" ,.")))
