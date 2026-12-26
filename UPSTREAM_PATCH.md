# Upstream Bug Report & Minimal Fix for `dl1683/irys-stateful-swarms`

## Summary: Silent Entry ID Collisions in 4 of 6 Published Example Blackboards

While auditing the 6 MIT-licensed benchmark snapshots in `dl1683/irys-stateful-swarms/examples/`, `bb-weaver` discovered **1,478 silently collided entry IDs** across 4 of the 6 snapshots:

| Snapshot | Total Entries | Unique IDs | Duplicate ID Keys | Collided Entries |
|---|---:|---:|---:|---:|
| `compare-credit-agreement-to-commitment-letter` | 2,400 | 1,197 | 736 | **1,203 (50.1%)** |
| `extract-transaction-entity-details` | 520 | 397 | 93 | **123 (23.7%)** |
| `draft-safe-agreement` | 390 | 305 | 65 | **85 (21.8%)** |
| `extract-lien-and-debt-information` | 538 | 471 | 61 | **67 (12.5%)** |
| `compare-merger-remedies` | 582 | 582 | 0 | 0 |
| `datadog-strategic-analysis` | 1,998 | 1,998 | 0 | 0 |

## Root Cause (`src/swarm/blackboard.py` lines 89–97 & `src/swarm/models.py` lines 15–33)

```python
# src/swarm/blackboard.py:89-97
def _ensure_unique_id(self, entry: Entry) -> None:
    if not hasattr(self, '_entry_index'):
        self._entry_index = {}
    if entry.id and entry.id in self._entry_index:
        from .models import gen_entry_id
        for _ in range(100):
            entry.id = gen_entry_id()
            if entry.id not in self._entry_index:
                break
```

When `_entry_counter` in `src/swarm/models.py` resets (e.g., resuming a snapshot, reloading across processes, or calling `reset_id_counters()`) while `self._entry_index` already holds `e1..e100+`:
1. `gen_entry_id()` retries 100 times (`e1..e100`), all of which collide with `self._entry_index`.
2. The loop silently exits **without raising or advancing past `max(existing_id)`**.
3. `add_entry()` appends the entry with the duplicate ID and **overwrites** `self._entry_index[entry.id]`, silently breaking provenance lookups and graph edge resolution (`supports` / `contradicts` / `supersedes`).

## Minimal Proposed Upstream Fix

1. Add a monotonic counter bump in `src/swarm/models.py`:

```python
def advance_entry_counter_past(existing_ids: list[str]) -> None:
    global _entry_counter
    max_seen = 0
    for eid in existing_ids:
        if eid.startswith("e") and eid[1:].isdigit():
            max_seen = max(max_seen, int(eid[1:]))
    with _id_lock:
        if max_seen >= _entry_counter:
            _entry_counter = max_seen
```

2. Update `_ensure_unique_id()` in `src/swarm/blackboard.py`:

```python
def _ensure_unique_id(self, entry: Entry) -> None:
    if not hasattr(self, "_entry_index"):
        self._entry_index = {}
    if not entry.id or entry.id in self._entry_index:
        from .models import advance_entry_counter_past, gen_entry_id
        advance_entry_counter_past(list(self._entry_index.keys()))
        entry.id = gen_entry_id()
        while entry.id in self._entry_index:
            entry.id = gen_entry_id()
```

This guarantees **O(1) amortized collision-free ID allocation** even after snapshot reloads or counter resets, with zero API changes.
