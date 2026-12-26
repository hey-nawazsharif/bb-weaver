"""Universal schema adapter for Irys Stateful Swarms and @iqidis/blackboard-mcp."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

SchemaKind = Literal["irys_python", "blackboard_mcp"]


@dataclass
class CanonicalEntry:
    idx: int
    raw: dict[str, Any]
    id: str
    type: str
    content: str
    document: str
    section: str
    evidence: str
    confidence: float
    status: str
    iteration: int
    worker_id: str
    tags: list[str] = field(default_factory=list)
    supports: list[str] = field(default_factory=list)
    contradicts: list[str] = field(default_factory=list)
    supersedes: list[str] = field(default_factory=list)
    addresses_signals: list[str] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        if self.evidence and self.evidence not in self.content:
            return f"{self.content} {self.evidence}".strip()
        return self.content.strip()


@dataclass
class CanonicalDocument:
    id: str
    name: str
    key_entities: list[str] = field(default_factory=list)
    read_status: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


def detect_schema(data: dict[str, Any]) -> SchemaKind:
    """Auto-detect whether a JSON payload is an Irys Python snapshot or MCP state."""
    if "blackboard_id" in data or "next_entry_num" in data:
        return "blackboard_mcp"
    for entry in data.get("entries", [])[:15]:
        if isinstance(entry, dict) and (
            "supports_entries" in entry
            or "contradicts_entries" in entry
            or isinstance(entry.get("created_by"), str)
        ):
            return "blackboard_mcp"
    return "irys_python"


def _as_str_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(x) for x in value if x is not None and str(x).strip()]


def _extract_source(raw: dict[str, Any]) -> tuple[str, str, str]:
    src = raw.get("source")
    if isinstance(src, dict):
        doc = str(src.get("document") or "").strip()
        sec = str(src.get("section") or "").strip()
        ev = str(src.get("evidence") or "").strip()
        return doc, sec, ev
    if isinstance(src, str):
        return src.strip(), "", ""
    return "", "", ""


def _extract_worker_and_iter(raw: dict[str, Any]) -> tuple[str, int]:
    cb = raw.get("created_by")
    if isinstance(cb, dict):
        worker_id = str(cb.get("worker_id") or "")
        iteration = cb.get("iteration", raw.get("iteration", 0))
    else:
        worker_id = str(cb or "")
        iteration = raw.get("iteration", 0)
    try:
        iter_int = int(iteration)
    except (TypeError, ValueError):
        iter_int = 0
    return worker_id, iter_int


def load_blackboard_file(path: str | Path) -> tuple[dict[str, Any], SchemaKind]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data, detect_schema(data)


def parse_entries(data: dict[str, Any], schema: SchemaKind | None = None) -> list[CanonicalEntry]:
    schema = schema or detect_schema(data)
    sup_key = "supports_entries" if schema == "blackboard_mcp" else "supports"
    con_key = "contradicts_entries" if schema == "blackboard_mcp" else "contradicts"
    sds_key = "supersedes_entries" if schema == "blackboard_mcp" else "supersedes"

    parsed: list[CanonicalEntry] = []
    for idx, raw in enumerate(data.get("entries", [])):
        if not isinstance(raw, dict):
            continue
        doc, sec, ev = _extract_source(raw)
        worker_id, iteration = _extract_worker_and_iter(raw)
        conf_raw = raw.get("confidence", 0.7)
        try:
            conf = max(0.0, min(1.0, float(conf_raw)))
        except (TypeError, ValueError):
            conf = 0.7
        supports = _as_str_list(raw.get(sup_key) or raw.get("supports") or raw.get("supports_entries"))
        contradicts = _as_str_list(raw.get(con_key) or raw.get("contradicts") or raw.get("contradicts_entries"))
        supersedes = _as_str_list(raw.get(sds_key) or raw.get("supersedes") or raw.get("supersedes_entries"))
        parsed.append(
            CanonicalEntry(
                idx=idx,
                raw=raw,
                id=str(raw.get("id") or f"e_anon_{idx}"),
                type=str(raw.get("type") or "observation").lower(),
                content=str(raw.get("content") or ""),
                document=doc,
                section=sec,
                evidence=ev,
                confidence=conf,
                status=str(raw.get("status") or "active").lower(),
                iteration=iteration,
                worker_id=worker_id,
                tags=_as_str_list(raw.get("tags")),
                supports=supports,
                contradicts=contradicts,
                supersedes=supersedes,
                addresses_signals=_as_str_list(raw.get("addresses_signals")),
            )
        )
    return parsed


def parse_documents(data: dict[str, Any]) -> list[CanonicalDocument]:
    docs: list[CanonicalDocument] = []
    for raw in data.get("documents", []):
        if not isinstance(raw, dict):
            continue
        profile = raw.get("structural_profile") if isinstance(raw.get("structural_profile"), dict) else {}
        key_entities = _as_str_list(profile.get("key_entities"))
        docs.append(
            CanonicalDocument(
                id=str(raw.get("id") or ""),
                name=str(raw.get("name") or raw.get("document") or ""),
                key_entities=key_entities,
                read_status=str(raw.get("read_status") or ""),
                raw=raw,
            )
        )
    return docs


def clone_blackboard(data: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(data)


def set_entry_refs(raw: dict[str, Any], schema: SchemaKind, field_name: str, values: list[str]) -> None:
    """Write support/contradict/supersede lists using the target schema's native keys."""
    key_map = {
        "supports": "supports_entries" if schema == "blackboard_mcp" else "supports",
        "contradicts": "contradicts_entries" if schema == "blackboard_mcp" else "contradicts",
        "supersedes": "supersedes_entries" if schema == "blackboard_mcp" else "supersedes",
    }
    target_key = key_map[field_name]
    deduped = list(dict.fromkeys(v for v in values if v))
    raw[target_key] = deduped
