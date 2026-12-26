# Blackboard Weaver (`bb-weaver`) — Go-To-Market & Hack2skill Submission Kit

Everything below is copy-paste ready so you maximize **Product Sense**, **Engineering**, AND **GTM (Visibility & Traction)** on **IRYS Presents Prove & Build**.

---

## 1. Hack2skill Dashboard Submission Copy

- **Project Title:** `Blackboard Weaver (bb-weaver): Graph Resurrection, Entity-Drift Reconciliation & Synthesis Survival for Irys Stateful Swarms`
- **Track:** `Challenge 02 — Open-Source Engineering & Building`
- **One-Line Tagline:** `Irys's swarm already finds the facts—bb-weaver connects them, fixing 1,478 real ID collisions, 0→+82 contradiction edges, entity drift & near-miss synthesis loss with zero LLM calls.`
- **Problem Statement:**
  Auditing all 6 published benchmark snapshots in `dl1683/irys-stateful-swarms` (6,428 entries) revealed why near-miss tasks fail:
  1. `0 / 6,428` entries carry a `contradicts` or `supersedes` edge—conflicting facts coexist silently.
  2. `1,478` silent Entry ID collisions corrupt 4 of 6 real snapshots (up to 50.1% collision rate in `compare-credit-agreement-to-commitment-letter`) due to a 100-retry cap in `src/swarm/blackboard.py:89-97`.
  3. Entity-name drift (`Zenith Petrochemical` vs `Zenith Petrochem`, `Pinnacle Industrial Solutions, Inc.` vs `Pinnacle Industrial Solutions`) slips through unflagged even when both names share exact hard IDs (`JAFZA-2019-08771`, `EIN 34-2187650`).
  4. `94.2%` avg of entries have flat `confidence ≥ 0.90`, neutralizing disputed-fact detection, and rare high-signal findings get buried before synthesis.
- **Solution & Impact:**
  `bb-weaver` is a zero-dependency Python 3.11+ library, CLI, stdio MCP server (drop-in beside `@iqidis/blackboard-mcp`), and interactive offline HTML Studio implementing 5 deterministic passes:
  - **ID Repair & Source-Preserving Deduplication:** 1,478 → 0 collisions, 264 exact dupes merged with zero dangling refs.
  - **Entity Drift & Lookalike Guard:** 17 real drift clusters caught (incl. Zenith & Pinnacle) while keeping 4 dangerous lookalike traps (`Zenith Petroleum Industries FZE`, `Pinnacle Industrial Services, Inc.`) strictly separate.
  - **Value Conflict Detector:** Window-scoped, multi-year 10-K aware conflict detection catching 21 real discrepancies (incl. `$150,000` vs `$50,000` agency fee and `9 months` vs `12 months` divestiture period).
  - **Graph Resurrection & Confidence Calibration:** `0 → +82` contradiction edges, `+1,342` corroboration edges, flat `≥ 0.90` confidence reduced `94.2% → 8.0%`, Health Score raised `37.9 → 96.6`.
  - **Synthesis Survival Contract:** Pins rare statutory/timeline/conflict findings before synthesis (`8/12` in-BB failed criteria surfaced directly + `1` deterministic `UCC §9-506(c)` legal-rule check injected).
  - **Upstream Contribution:** Includes [`UPSTREAM_PATCH.md`](UPSTREAM_PATCH.md) with an 8-line fix for `dl1683/irys-stateful-swarms`.
- **Tech Stack:** `Python 3.11+ (stdlib only), JSON-RPC 2.0 MCP Server, HTML5/Canvas Offline Studio (GitHub Pages), unittest`
- **Verification:** `F1 = 1.000 (TP=9, TN=7, FP=0, FN=0)` on labeled fault-injection suite; all 5 unit/CLI/MCP/real-Harvey-LAB regression tests pass in `2.2s`; full 6,428-entry benchmark runs in `3.41s` with zero API keys.
- **Links to fill after pushing:**
  - GitHub Repo: `https://github.com/hey-nawazsharif/bb-weaver`
  - Live Studio (GitHub Pages): `https://hey-nawazsharif.github.io/bb-weaver/`
  - Demo Video (90s): `<youtube-or-loom-url>`
  - Upstream Issue / PR on `dl1683/irys-stateful-swarms`: `<issue-or-pr-url>`

---

## 2. X / Twitter Launch Thread (Tag `@irys` / Hack2skill & `#ProveItWithIRYS`)

**Tweet 1 (Hook):**
I audited all 6 published Harvey LAB blackboards in `dl1683/irys-stateful-swarms` (6,428 entries) and found something wild:

• 0 / 6,428 entries have a `contradicts` edge
• 1,478 silent Entry ID collisions (50.1% in Credit Agreement!)
• 94.2% avg confidence ≥ 0.90

So I built **Blackboard Weaver (`bb-weaver`)** — zero API keys, 3.4s runtime. 🧵👇 #ProveItWithIRYS

**Tweet 2 (The Hidden Bug):**
Bug #1 in `src/swarm/blackboard.py:89-97`: `_ensure_unique_id()` stops after 100 retries when the counter resets, silently overwriting `_entry_index[id]`.
In `compare-credit-agreement`, 2,400 entries collapse into only 1,197 unique IDs.
`bb-weaver` repairs all 1,478 collisions AND includes an 8-line upstream patch.

**Tweet 3 (The Near-Miss Discovery):**
Remember the two README near-misses in Irys?
Both answers were ALREADY inside the blackboard:
• `Zenith Petrochemical` vs `Zenith Petrochem` (same `JAFZA-2019-08771`)
• `Pinnacle Industrial Solutions, Inc.` vs `Pinnacle Industrial Solutions` (same `EIN 34-2187650`)

`bb-weaver` catches BOTH — AND keeps lookalike traps (`Zenith Petroleum FZE`, `Pinnacle Services`) strictly separate.

**Tweet 4 (Proof Across All 6 Real Blackboards):**
Zero LLM calls, 3.41 seconds total:
✅ 1,478 → 0 ID collisions
✅ 0 → +82 `contradicts` edges, +1,342 `supports` edges
✅ 17 entity-drift clusters + 4 lookalike guards
✅ 21 cross-doc value conflicts (incl. $150k vs $50k agency fee)
✅ 94.2% → 8.0% flat conf ≥ 0.90
✅ Synthetic F1: 1.000 (0 FP)

**Tweet 5 (Try It + Honest Caveat):**
Drop it right beside `@iqidis/blackboard-mcp` as a 5-tool MCP server, run the zero-dep CLI, or drag-and-drop any blackboard JSON into the offline interactive Studio.
Honest caveat: pinning proves the facts survive into synthesis; re-running Harvey LAB LLM synthesis is the next test.
Repo + live Studio + upstream patch: https://github.com/hey-nawazsharif/bb-weaver | https://hey-nawazsharif.github.io/bb-weaver/

---

## 3. LinkedIn Post

> I spent time digging into the real published benchmark traces of `dl1683/irys-stateful-swarms` (Irys's #1 Harvey LAB architecture) for **IRYS Presents Prove & Build** — and discovered that its biggest remaining gap isn't the LLM. It's the graph layer underneath it.
>
> Across all 6 published blackboards (6,428 entries):
> • **0 contradiction edges** existed anywhere — even where `Zenith Petrochemical` and `Zenith Petrochem` shared the exact same `JAFZA-2019-08771` license inside the same run.
> • **1,478 Entry ID collisions** silently corrupted 4 of 6 snapshots (50.1% in `compare-credit-agreement`).
> • **94.2% (avg) of entries** sat at `confidence ≥ 0.90`, flattening uncertainty signals.
>
> So I built **Blackboard Weaver (`bb-weaver`)**: a zero-dependency, deterministic reconciliation layer + stdio MCP server + interactive offline Studio that runs in **3.4 seconds with zero API keys**.
>
> What it delivered on real Harvey LAB data:
> • Repaired **1,478 → 0** ID collisions + collapsed **264** exact duplicates while preserving every source citation
> • Resurrected **0 → +82** `contradicts` edges and **+1,342** `supports` edges
> • Caught **17** entity-drift clusters (incl. Zenith & Pinnacle) while guarding **4** lookalike false positives (`Zenith Petroleum`, `Pinnacle Services`)
> • Flagged **21** real cross-document value conflicts (incl. `$150,000` vs `$50,000` agency fee and `9-month` vs `12-month` divestiture period) while cleanly ignoring multi-year 10-K evolution & 51%/49% splits
> • Achieved **F1 = 1.000 (0 false positives)** on a 16-case fault-injection benchmark
> • Submitted an exact 8-line upstream patch (`UPSTREAM_PATCH.md`) for the ID collision bug
>
> Try the offline Studio (drag-and-drop your own `state.json`), CLI, or MCP server here: https://github.com/hey-nawazsharif/bb-weaver | Live Demo: https://hey-nawazsharif.github.io/bb-weaver/
>
> #ProveItWithIRYS #AI #AIAgents #OpenSource #MCP #Hack2skill

---

## 4. 90-Second Demo Video Script (Screen Recording)

- **0:00–0:15 (Hook):** Show `README.md` aggregate table. *"Irys Stateful Swarms beats frontier models on Harvey LAB without fine-tuning. I audited its 6 published blackboards—6,428 entries—and found 0 contradiction edges and 1,478 silent ID collisions."*
- **0:15–0:35 (Live CLI + Real Bug):** Run `python3 -m bb_weaver.cli audit compare-credit-agreement...` → highlight `1197/2400 unique IDs`, then run `weave` → `Health 9.9 -> 89.8`, `1,203 collisions repaired`, `$150,000 vs $50,000 agency fee` caught in 1.2s!
- **0:35–1:00 (Interactive Studio — The Wow Moment):** Open `docs/index.html`, select `extract-transaction-entity-details` → **Entity Drift & Lookalikes** tab (`Zenith Petrochemical` ↔ `Zenith Petrochem` anchored on `JAFZA-2019-08771`, while `Zenith Petroleum Industries FZE` is guarded as `DO NOT MERGE`!). Switch to **Woven Graph Explorer** and click a red conflict node. Switch to **Confidence Calibration** (red wall at `0.9–1.0` → green calibrated spread).
- **1:00–1:18 (Near-Miss Rescue & Honesty):** Open **Near-Miss Rescue** tab showing the 15 real `scores.json` failed criteria (12 in BB, 8 rescued from BB, 1 rule-injected `UCC §9-506(c)`, 2 honest extraction gaps).
- **1:18–1:30 (CTA):** Show `UPSTREAM_PATCH.md` + MCP config alongside `@iqidis/blackboard-mcp`. *"Zero API keys, MIT licensed, works in Claude Code & Codex today."*

---

## 5. Direct Email / GitHub Issue Note to Irys (`devansh@iqidis.ai`)

> **Subject:** Found silent ID collisions (1,478/6,428) + 8-line fix & open-source graph/drift layer for `irys-stateful-swarms`
>
> Hi Devansh & Irys team,
>
> Huge fan of the stateful swarm paradigm — while building **Blackboard Weaver (`bb-weaver`)** for IRYS Presents Prove & Build, I audited all 6 published snapshots in `examples/` and wanted to share a concrete bug + minimal fix right away:
>
> 1. **Bug in `src/swarm/blackboard.py:89-97`:** `_ensure_unique_id()` stops after 100 retries when `_entry_counter` resets below existing IDs, causing silent overwrites in `self._entry_index` (**1,203 collisions in `compare-credit-agreement`, 123 in `extract-transaction-entity`, 85 in `draft-safe-agreement`, 67 in `extract-lien-and-debt`**). Minimal 8-line fix is in `UPSTREAM_PATCH.md`.
> 2. **`bb-weaver` (MIT, zero deps, stdio MCP + CLI + offline Studio):** deterministically repairs IDs, catches entity-name drift (`Zenith Petrochem`/`Petrochemical` via `JAFZA-2019-08771`; `Pinnacle Industrial Solutions` via `EIN 34-2187650`) while guarding lookalikes, resurrects `contradicts`/`supports` edges (`0 → +82` contradicts across the 6 snapshots), calibrates flat `0.9+` confidence, and emits a Synthesis Survival Contract.
>
> Repo: https://github.com/hey-nawazsharif/bb-weaver · Interactive Studio: https://hey-nawazsharif.github.io/bb-weaver/
> Happy to open a clean upstream PR for the ID collision fix if useful!
>
> Best,
> Nawaz Sharif
