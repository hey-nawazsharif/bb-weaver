"""Pass 3: Cross-document numeric, percentage, duration, and monetary conflict detection."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from .models import CanonicalEntry

_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "have", "been", "were", "will",
    "would", "could", "should", "into", "over", "under", "than", "then", "also", "such",
    "more", "most", "some", "other", "both", "each", "only", "when", "where", "which",
    "while", "about", "after", "before", "between", "through", "during", "per", "its",
    "their", "there", "these", "those", "does", "not", "all", "any", "are", "was", "has",
    "had", "can", "may", "but", "who", "what", "how", "why", "usd", "eur", "gbp", "inr",
    "document", "section", "entry", "states", "notes", "specifies", "requires", "required",
    "identified", "proposed", "draft", "agreement", "filing", "report", "total", "amount",
    "percent", "percentage", "dollar", "dollars", "million", "billion", "thousand",
    "month", "months", "year", "years", "day", "days", "week", "weeks",
}

_PCT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*%")
_DUR_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*[- ]?\s*(day|days|week|weeks|month|months|year|years)\b", re.I)
_MONEY_RE = re.compile(
    r"(?:\$|USD\s*|EUR\s*|€)(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*(billion|million|thousand|bn|mm|m|b|k)?\b",
    re.I,
)

# High-value commercial/legal term slots that reliably compare apples-to-apples across documents
_SLOT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("divestiture_period", re.compile(r"divestiture\s+(?:period|timeline|window)", re.I)),
    ("agency_fee", re.compile(r"(?:administrative\s+)?(?:agent|agency)\s+fee", re.I)),
    ("soft_call", re.compile(r"soft\s+call", re.I)),
    ("ownership_stake", re.compile(r"(?:ownership|equity)\s+(?:stake|interest)|holds?\s+\d+(?:\.\d+)?%", re.I)),
    ("note_principal", re.compile(r"(?:principal\s+amount|original\s+principal|face\s+amount|outstanding\s+balance)", re.I)),
    ("commitment_amount", re.compile(r"aggregate\s+principal\s+amount|term\s+loan\s+b\s+facility|lc\s+amount", re.I)),
    ("interest_margin", re.compile(r"interest\s+rate\s+margin|applicable\s+margin|spread", re.I)),
    ("sofr_floor", re.compile(r"sofr\s+floor", re.I)),
    ("supply_agreement", re.compile(r"transitional\s+supply\s+agreement", re.I)),
    ("tech_transfer", re.compile(r"technology\s+transfer", re.I)),
    ("notice_period", re.compile(r"notice\s+period|prior\s+written\s+notice", re.I)),
    ("reinvestment_period", re.compile(r"reinvestment\s+period", re.I)),
    ("expiry_window", re.compile(r"cure\s+period|grace\s+period|indemnity\s+survival|survival\s+period", re.I)),
]


@dataclass
class ValueConflict:
    conflict_id: str
    slot: str
    value_kind: str  # "money" | "percentage" | "duration"
    anchor: str
    entry_a: str
    entry_b: str
    doc_a: str
    doc_b: str
    value_a: str
    value_b: str
    numeric_a: float
    numeric_b: float
    rel_delta: float
    severity: str
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "conflict_id": self.conflict_id,
            "slot": self.slot,
            "value_kind": self.value_kind,
            "anchor": self.anchor,
            "entry_a": self.entry_a,
            "entry_b": self.entry_b,
            "doc_a": self.doc_a,
            "doc_b": self.doc_b,
            "value_a": self.value_a,
            "value_b": self.value_b,
            "rel_delta": round(self.rel_delta, 3),
            "severity": self.severity,
            "explanation": self.explanation,
        }


def _money_to_float(num_str: str, unit: str | None) -> float:
    base = float(num_str.replace(",", ""))
    u = (unit or "").lower()
    if u in {"billion", "bn", "b"}:
        return base * 1_000_000_000
    if u in {"million", "mm", "m"}:
        return base * 1_000_000
    if u in {"thousand", "k"}:
        return base * 1_000
    return base


def _dur_to_days(num_str: str, unit: str) -> float:
    val = float(num_str)
    u = unit.lower().rstrip("s")
    mult = {"day": 1.0, "week": 7.0, "month": 30.0, "year": 365.0}[u]
    return val * mult


def _extract_typed_values(text: str) -> list[tuple[str, str, float]]:
    """Return list of (kind, display_value, normalized_float)."""
    vals: list[tuple[str, str, float]] = []
    for m in _MONEY_RE.finditer(text):
        num = _money_to_float(m.group(1), m.group(2))
        if num >= 1_000:  # avoid noisy "$1", "$50" incidental citations
            vals.append(("money", m.group(0).strip(), num))
    for m in _PCT_RE.finditer(text):
        num = float(m.group(1))
        if 0 < num <= 100:
            vals.append(("percentage", m.group(0).strip(), num))
    for m in _DUR_RE.finditer(text):
        num = float(m.group(1))
        if num > 0:
            vals.append(("duration", m.group(0).strip(), _dur_to_days(m.group(1), m.group(2))))
    return vals


def _extract_anchors(text: str) -> list[str]:
    """Extract proper-noun anchor tokens for matching two entries on the same entity/precedent."""
    # Case IDs (e.g., M.10891, OH-2021-0109455), or capitalized brand names
    anchors = set()
    for m in re.finditer(r"\b(M\.\d{4,6}|[A-Z]{2}-\d{4}-\d{5,8})\b", text):
        anchors.add(m.group(1).upper())
    for m in re.finditer(r"\b([A-Z][a-z]{3,}(?:[A-Z][a-z]+)?)\b", text):
        w = m.group(1).lower()
        if w not in _STOPWORDS and w not in {
            "section", "clause", "article", "schedule", "exhibit", "table", "page", "part",
            "term", "loan", "credit", "note", "first", "second", "third", "final", "initial",
            "trust", "fund", "corp", "total", "annual", "monthly", "seller", "buyer",
            "beneficiary", "applicant", "debtor", "lender", "borrower", "agent", "filing",
            "active", "lapsed", "march", "april", "may", "june", "july", "august",
            "january", "february", "september", "october", "november", "december",
            "state", "united", "states", "european", "commission", "federal", "national",
            "proposed", "case", "hit", "screening", "rule", "ofac", "ucc", "kyc", "aml",
            "swift", "iban", "jafza", "ohio", "swiss", "french", "russian", "dubai",
            "however", "although", "while", "because", "under", "within", "across",
            "despite", "whereas", "according", "specifically", "additional", "existing",
        }:
            anchors.add(w)
    return sorted(anchors)


def _match_slots(text: str) -> list[str]:
    return [name for name, pat in _SLOT_PATTERNS if pat.search(text)]


def _is_explicit_deviation_language(text: str) -> bool:
    return bool(
        re.search(
            r"\b(deviat|inconsistent|mismatch|conflict|discrepanc|differs?\s+from|versus|\bvs\.?\b|reduced\s+from|increased\s+from|tightened|shortened|exceeds)\b",
            text,
            re.I,
        )
    )


_FILING_YEAR_RE = re.compile(r"\b(20\d{2})\b")


def _extract_filing_year(doc_name: str) -> int | None:
    m = _FILING_YEAR_RE.search(doc_name)
    return int(m.group(1)) if m else None


def _extract_window_values(text: str, match: re.Match[str], allowed_kinds: set[str], radius: int = 55) -> list[tuple[str, str, float]]:
    """Extract typed values ONLY within ±radius chars of the slot keyword match."""
    lo = max(0, match.start() - radius)
    hi = min(len(text), match.end() + radius)
    window = text[lo:hi]
    vals = [v for v in _extract_typed_values(window) if v[0] in allowed_kinds]
    return vals


def _extract_subject_pair(text: str) -> set[str]:
    """Return lowercased proper-name phrases (2+ chars) near ownership/debt sentences."""
    # Prefer surnames / distinctive tokens that identify a specific shareholder or case
    toks = set()
    for m in re.finditer(r"\b(M\.\d{4,6}|[A-Z]{2}-\d{4}-\d{5,8})\b", text):
        toks.add(m.group(1).upper())
    for m in re.finditer(r"\b([A-Z][a-z]{3,})\b", text):
        w = m.group(1).lower()
        if w not in _STOPWORDS and w not in {
            "section", "clause", "article", "schedule", "exhibit", "table", "page", "part",
            "term", "loan", "credit", "note", "first", "second", "third", "final", "initial",
            "trust", "fund", "corp", "total", "annual", "monthly", "seller", "buyer",
            "beneficiary", "applicant", "debtor", "lender", "borrower", "agent", "filing",
            "active", "lapsed", "march", "april", "may", "june", "july", "august",
            "january", "february", "september", "october", "november", "december",
            "state", "united", "states", "european", "commission", "federal", "national",
            "proposed", "case", "hit", "screening", "rule", "ofac", "ucc", "kyc", "aml",
            "swift", "iban", "jafza", "ohio", "swiss", "french", "russian", "dubai",
            "holding", "holdings", "group", "family", "industrial", "industries", "trading",
            "equity", "ownership", "stake", "interest", "direct", "indirect", "beneficial",
            "owner", "shareholder", "member", "partner", "partners", "capital", "investments",
            "petrochemical", "petrochem", "commercial", "invoice", "application", "kyc",
            "percent", "percentage", "amount", "principal", "balance", "facility", "senior",
            "however", "although", "while", "because", "under", "within", "across",
            "despite", "whereas", "according", "specifically", "additional", "existing",
        }:
            toks.add(w)
    return toks


def detect_value_conflicts(
    entries: list[CanonicalEntry],
    *,
    max_conflicts: int = 80,
) -> list[ValueConflict]:
    """Detect incompatible cross-document values anchored to the same slot & entity.

    Applies three precision guards:
      1. Window-scoped extraction (±55 chars around the slot keyword).
      2. Multi-year filing awareness (values from different annual SEC filing years
         are downgraded to `temporal_change` rather than false contradictions).
      3. Strict subject-token overlap for `ownership_stake` and `note_principal` so
         two different shareholders (e.g., 51% Trust vs 38% Holdings) are never paired.
    """
    buckets: dict[tuple[str, str, str], list[tuple[CanonicalEntry, str, float, set[str]]]] = defaultdict(list)

    for e in entries:
        if e.status != "active" or e.type in {"strategy", "gap"}:
            continue
        if not e.document:
            continue
        # Skip meta/comparison sentences that already quote a delta ("reduced from X to Y", "vs")
        if re.search(r"\b(from\s+\S+\s+to\s+\S+|instead\s+of|deviation\s+from|inconsistent\s+with)\b", e.content, re.I):
            continue
        subjects = _extract_subject_pair(e.content)
        for slot, pat in _SLOT_PATTERNS:
            m = pat.search(e.content)
            if not m:
                continue
            allowed_kinds = _slot_value_kinds(slot)
            slot_vals = _extract_window_values(e.content, m, allowed_kinds, radius=55)
            # Require unambiguous single value in the local window (ignore "6+6" lists or compound clauses)
            if len(slot_vals) != 1:
                continue
            kind, disp, norm = slot_vals[0]
            if slot in {"agency_fee", "sofr_floor", "soft_call", "divestiture_period", "tech_transfer", "supply_agreement", "reinvestment_period"}:
                buckets[(slot, kind, "global")].append((e, disp, norm, subjects))
            else:
                for subj in sorted(subjects)[:4]:
                    buckets[(slot, kind, subj)].append((e, disp, norm, subjects))

    conflicts: list[ValueConflict] = []
    seen_pairs: set[tuple[str, ...]] = set()
    c_idx = 0

    for (slot, kind, anchor), items in sorted(buckets.items()):
        if len(items) < 2:
            continue
        for i in range(len(items)):
            ea, disp_a, num_a, sub_a = items[i]
            doc_a = ea.document.split(";")[0].strip()
            yr_a = _extract_filing_year(doc_a)
            for j in range(i + 1, len(items)):
                eb, disp_b, num_b, sub_b = items[j]
                doc_b = eb.document.split(";")[0].strip()
                if doc_a == doc_b:
                    continue
                if num_a <= 0 or num_b <= 0:
                    continue
                # Guard: different annual filing years (e.g. 2022 10-K vs 2025 10-K) reflect evolution, not contradiction
                yr_b = _extract_filing_year(doc_b)
                if yr_a and yr_b and yr_a != yr_b and re.search(r"000\d{7}-\d{2}-\d{6}|10-k", doc_a + doc_b, re.I):
                    continue
                hi, lo = max(num_a, num_b), min(num_a, num_b)
                rel_delta = (hi - lo) / hi
                if kind == "duration" and rel_delta < 0.08:
                    continue
                if kind in {"money", "percentage"} and rel_delta < 0.04:
                    continue
                if kind == "money" and hi / lo > 25:
                    continue
                if slot == "ownership_stake":
                    # Ignore 100% totals & complementary splits (51% + 49% = 100%)
                    if hi >= 99.9 or abs((num_a + num_b) - 100.0) < 0.5:
                        continue
                    # Require at least 2 shared subject tokens (e.g. BOTH the holder AND target entity!)
                    if len(sub_a & sub_b) < 2:
                        continue
                if slot == "note_principal" and len(sub_a & sub_b) < 2:
                    continue
                # For global precedent comparisons (e.g. M.10891 vs M.9876), require case/doc compatibility
                case_a = {t for t in sub_a if t.startswith("M.")}
                case_b = {t for t in sub_b if t.startswith("M.")}
                if case_a and case_b and not (case_a & case_b):
                    # Different precedent cases with different numbers — skip unless comparing to proposed remedy
                    if not ("m11247" in (doc_a + doc_b).lower() or "proposed" in (doc_a + doc_b).lower()):
                        continue

                pair_key = (slot, *sorted((ea.id, eb.id)))
                sig_key = (slot, *sorted((f"{doc_a}:{disp_a.lower()}", f"{doc_b}:{disp_b.lower()}")))
                if pair_key in seen_pairs or sig_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)
                seen_pairs.add(sig_key)

                already_flagged = _is_explicit_deviation_language(ea.content) or _is_explicit_deviation_language(eb.content)
                if slot in {"agency_fee", "divestiture_period", "ownership_stake", "commitment_amount", "note_principal", "reinvestment_period"}:
                    severity = "critical" if rel_delta >= 0.2 else "high"
                else:
                    severity = "high" if rel_delta >= 0.25 else "medium"

                c_idx += 1
                conflicts.append(
                    ValueConflict(
                        conflict_id=f"vc_{c_idx:03d}",
                        slot=slot,
                        value_kind=kind,
                        anchor=anchor,
                        entry_a=ea.id,
                        entry_b=eb.id,
                        doc_a=doc_a,
                        doc_b=doc_b,
                        value_a=disp_a,
                        value_b=disp_b,
                        numeric_a=num_a,
                        numeric_b=num_b,
                        rel_delta=rel_delta,
                        severity=severity,
                        explanation=(
                            f"[{slot}] {disp_a} ({doc_a}, {ea.id}) vs {disp_b} ({doc_b}, {eb.id})"
                            + (" — mentions variance, link explicitly" if already_flagged else " — unlinked cross-doc variance")
                        ),
                    )
                )
                if len(conflicts) >= max_conflicts:
                    return conflicts

    sev_order = {"critical": 0, "high": 1, "medium": 2}
    conflicts.sort(key=lambda c: (sev_order.get(c.severity, 9), -c.rel_delta))
    return conflicts


def _slot_value_kinds(slot: str) -> set[str]:
    if slot in {"divestiture_period", "supply_agreement", "tech_transfer", "notice_period", "reinvestment_period", "expiry_window"}:
        return {"duration"}
    if slot in {"ownership_stake", "interest_margin", "sofr_floor"}:
        return {"percentage"}
    if slot in {"agency_fee", "note_principal", "commitment_amount"}:
        return {"money"}
    return {"money", "percentage", "duration"}
