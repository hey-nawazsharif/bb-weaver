# Blackboard Weaver (`bb-weaver`)

> **Irys's swarm already finds the facts. It just doesn't connect them.**
>
> Deterministic **ID collision repair**, **entity-name drift reconciliation**, **lookalike false-positive guarding**, **cross-document value-conflict wiring**, **confidence calibration**, and **Synthesis-Survival Pinboards** for [Irys Stateful Swarms](https://github.com/dl1683/irys-stateful-swarms) and `@iqidis/blackboard-mcp`.
>
> **Zero LLM API keys. Zero external dependencies. 3.4 seconds across 6,428 real Harvey LAB entries.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](#quickstart)
[![Zero Dependencies](https://img.shields.io/badge/runtime_deps-0-brightgreen.svg)](#quickstart)
[![Synthetic F1](https://img.shields.io/badge/synthetic_F1-1.000_(0_FP)-success.svg)](benchmarks/BENCHMARK_REPORT.md)
[![Live Studio](https://img.shields.io/badge/live_studio-GitHub_Pages-8b5cf6.svg)](https://hey-nawazsharif.github.io/bb-weaver/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

> **Interactive Studio (Live):** https://hey-nawazsharif.github.io/bb-weaver/ — inspect all 6 real Harvey LAB blackboards, entity drift, lookalike guards, woven graph, confidence calibration, or drag-and-drop your own `state.json`.
>
> **Demo Video (1080p, 2:18, narrated):** [`demo/bb_weaver_demo.mp4`](https://github.com/hey-nawazsharif/bb-weaver/raw/main/demo/bb_weaver_demo.mp4) · Subtitles: [`demo/bb_weaver_demo.srt`](demo/bb_weaver_demo.srt)

---

## Why We Built This (Measured Directly on Irys's Published Data)

Auditing all **6 MIT-licensed benchmark blackboards** in `dl1683/irys-stateful-swarms/examples/` (`6,428` entries) alongside Irys's own `FAILURE_ANALYSIS.md` uncovered **four concrete structural gaps**:

1. **The cross-reference graph is dead on contradictions:** **`0 / 6,428` (`0.0%`)** entries have a `contradicts` edge and **`0 / 6,428`** have a `supersedes` edge. Even when conflicting facts sit inside the exact same blackboard, they are never linked.
2. **Silent Entry ID collisions corrupt 4 of 6 snapshots:** **`1,478` collided entry IDs** (e.g., `compare-credit-agreement-to-commitment-letter` has 2,400 entries but only **1,197 unique IDs** — a **50.1%** collision rate caused by `_ensure_unique_id()` stopping after 100 retries in `src/swarm/blackboard.py:89-97`). See [`UPSTREAM_PATCH.md`](UPSTREAM_PATCH.md) for the exact 8-line upstream fix.
3. **Entity-name drift & near-miss synthesis loss:** In the exact near-miss tasks cited in Irys's README, **both variants were already inside the blackboard**:
   - `extract-transaction-entity-details` (80/85): `Zenith Petrochemical Industries LLC` vs `Zenith Petrochem Industries LLC` (sharing `JAFZA-2019-08771` & `Plot C-47`), while `Zenith Petroleum Industries FZE` is a separate lookalike watchlist hit.
   - `extract-lien-and-debt-information` (54/59): `Pinnacle Industrial Solutions, Inc.` vs `Pinnacle Industrial Solutions` (sharing `EIN 34-2187650` & `Org ID 2187650`), while `Pinnacle Industrial Services, Inc.` is a separate false-positive debtor.
   - `compare-merger-remedies` (56/61): Exact `12 months (8+4)` and `within 2 years` terms sat in `e3519` and `e3505` — buried under 580 entries before synthesis.
4. **Confidence is flat:** **`94.2%`** avg (`97.0%` pooled) of entries sit at `confidence ≥ 0.90`, neutralizing Irys's own disputed-detection thresholds.

---

## Aggregate Results (All 6 Real Irys Snapshots)

| Metric | Raw Irys Baseline | After `bb-weaver` |
|---|---:|---:|
| Entries audited | 6,428 | 6,164 (`-264` exact dupes merged, sources preserved) |
| Entry ID collisions | **1,478** (4/6 snapshots) | **0** (original IDs preserved in `weaver_legacy_id`) |
| `contradicts` edge refs | **0** | **+82** |
| `supports` edge refs added | — | **+1,342** |
| Entity-drift clusters detected | 0 | **17** (incl. Zenith & Pinnacle!) |
| Lookalike false-positive guards | 0 | **4** (`Zenith Petroleum`, `Pinnacle Services` kept separate!) |
| Cross-doc value conflicts | 0 | **21** (incl. `$150k` vs `$50k` agency fee, `9mo` vs `12mo` divestiture) |
| Avg entries with `confidence ≥ 0.90` | 94.2% | **8.0%** (evidence-calibrated spread) |
| Avg Blackboard Health Score (0–100) | 37.9 | **96.6** |
| Total runtime (all 6,428 entries) | — | **3,411 ms** |
| Synthetic fault-injection suite (16 cases) | — | **TP=9, TN=7, FP=0, FN=0 (F1 = 1.000)** |

Full per-task numbers, all 15 `scores.json` near-miss probes, and honest limitations: [`benchmarks/BENCHMARK_REPORT.md`](benchmarks/BENCHMARK_REPORT.md).

---

## How `bb-weaver` Works (5 Deterministic Passes)

```text
Raw Blackboard JSON (irys-stateful-swarms OR @iqidis/blackboard-mcp)
   │
   ├─► Pass 1: ID Repair & Dedupe       ── fixes collisions past max(id), collapses exact dupes preserving all sources
   ├─► Pass 2: Entity Drift & Lookalike ── links suffixes/abbreviations via hard IDs (EIN/JAFZA/OrgID); guards lookalikes
   ├─► Pass 3: Value Conflict Detector  ── window-scoped (±55 chars), temporal-10-K aware, owner/target scoped
   ├─► Pass 4: Graph Weaver & Calibrate ── populates supports/contradicts edges, calibrates flat conf, spawns signals
   └─► Pass 5: Synthesis Pinboard       ── ranks rare/statutory/conflicted facts into a Mandatory Inclusion Contract
   │
   ▼
Woven Blackboard JSON (native schema preserved) + Reconciliation Report + Offline HTML Studio
```

## Quickstart

Requires only **Python 3.11+** (zero pip packages needed):

```bash
git clone https://github.com/hey-nawazsharif/bb-weaver.git
cd bb-weaver
export PYTHONPATH=src

# 1. Read-only health & defect audit (exit code 2 with --strict on critical defects)
python3 -m bb_weaver.cli audit path/to/blackboard.json
python3 -m bb_weaver.cli audit path/to/state.json --strict --json

# 2. Repair, reconcile, weave edges & generate Synthesis Survival Contract
python3 -m bb_weaver.cli weave path/to/blackboard.json \
  -o out/woven.json \
  --report-json out/report.json \
  --pinboard-md out/SYNTHESIS_CONTRACT.md

# 3. Print just the Synthesis Survival Contract
python3 -m bb_weaver.cli pinboard path/to/blackboard.json --budget 35

# 4. Run unit, MCP stdio, CLI & real Harvey LAB regression tests
python3 -m unittest discover -s tests -v

# 5. Open the interactive offline Studio in your browser (or deploy docs/ to GitHub Pages)
open docs/index.html
```

## Drop-In MCP Server (Claude Code & Codex)

`bb-weaver` ships a zero-dependency stdio JSON-RPC 2.0 MCP server (`src/bb_weaver/mcp_server.py`) with 5 tools that sit right beside `@iqidis/blackboard-mcp`:

- `weaver_audit` — full structural audit & 0–100 Health Score
- `weaver_reconcile` — run all 5 passes & write native-schema woven JSON
- `weaver_entity_drift` — cross-document legal-name drift + lookalike guards
- `weaver_value_conflicts` — monetary, percentage & duration conflict detection
- `weaver_pinboard` — generate Synthesis Survival Contract markdown

```json
{
  "mcpServers": {
    "blackboard": { "command": "npx", "args": ["@iqidis/blackboard-mcp"] },
    "bb-weaver": {
      "command": "python3",
      "args": ["-m", "bb_weaver.mcp_server"],
      "env": { "PYTHONPATH": "/path/to/bb-weaver/src" }
    }
  }
}
```

## Honest Positioning vs. Other Irys Ecosystem Projects

- **`@iqidis/blackboard-mcp`** — persistent typed memory substrate (where entries live)
- **`blackboard-guard`** — quote grounding, arithmetic recompute, taint decay & convergence checks
- **`Live Witness`** — source staleness re-checking when underlying files change
- **`IrysGuard`** — WAL / fsync durability & multi-process locking
- **`bb-weaver` (this repo)** — **graph resurrection (`contradicts`/`supports`), ID collision repair, entity-drift reconciliation + lookalike guarding, cross-doc value conflicts, confidence calibration, and Synthesis-Survival Pinboards**

### Known Limitations
- **Deterministic, not semantic:** Uses regex, legal-suffix normalization, hard-ID anchoring, slot-window extraction, and IDF rarity. It does not replace LLM/human judgment on subtle paraphrased legal arguments.
- **Downstream lift requires re-synthesis:** We prove that **12/15** failed criteria across 3 real near-miss tasks were already inside the blackboard and **8/12** are directly rescued into the Pinboard (+1 rule-injected `UCC §9-506(c)` check). Measuring final Harvey LAB binary all-pass delta requires running Irys's LLM synthesizer with the Survival Contract attached.

## Repository Layout

- `src/bb_weaver/` — zero-dep Python package (`models.py`, `id_repair.py`, `entity_drift.py`, `value_conflicts.py`, `graph_weaver.py`, `survival_pinboard.py`, `pipeline.py`, `cli.py`, `mcp_server.py`, `studio.py`)
- `benchmarks/` — live benchmark runner (`run_benchmarks.py`), `results.json`, and `BENCHMARK_REPORT.md`
- `docs/index.html` — self-contained offline interactive Studio (GitHub Pages ready!)
- `tests/test_bb_weaver.py` — unit, MCP stdio, CLI & real Harvey LAB regression tests
- `UPSTREAM_PATCH.md` — exact root cause & 8-line fix for `dl1683/irys-stateful-swarms`
- `GTM_KIT.md` — ready-to-paste Hack2skill submission copy, X thread, LinkedIn post & 90s demo script

## License

MIT — built by Nawaz Sharif for **IRYS Presents Prove & Build** (Challenge 02). Sample benchmark data referenced from [`dl1683/irys-stateful-swarms`](https://github.com/dl1683/irys-stateful-swarms) (MIT License).
