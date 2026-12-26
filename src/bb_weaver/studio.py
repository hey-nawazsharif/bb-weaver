"""Generate the self-contained offline Blackboard Weaver Studio HTML (zero external CDNs)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_compact_payload(results: dict[str, Any]) -> dict[str, Any]:
    compact: dict[str, Any] = {
        "totals": results["totals"],
        "synthetic": {
            k: results["synthetic_benchmark"][k]
            for k in ("total_cases", "tp", "tn", "fp", "fn", "precision", "recall", "f1")
        },
        "near_miss_rescue": results["near_miss_rescue"],
        "tasks": [],
    }
    for r in results["real_tasks"]:
        rep = r["report"]
        compact["tasks"].append({
            "task": r["task"],
            "official_score": r["official_score"],
            "schema": rep["schema"],
            "runtime_ms": rep["runtime_ms"],
            "health_before": rep["health_before"],
            "health_after": rep["health_after"],
            "id_repair": {
                k: rep["id_repair"][k]
                for k in (
                    "total_entries_before", "unique_ids_before", "duplicate_id_keys",
                    "collided_entries_remapped", "exact_duplicates_collapsed", "sources_merged",
                    "total_entries_after", "sample_remaps",
                )
            },
            "graph": {
                "supports_before": rep["graph"]["supports_before"],
                "supports_added": rep["graph"]["supports_added"],
                "contradicts_before": rep["graph"]["contradicts_before"],
                "contradicts_added": rep["graph"]["contradicts_added"],
                "signals_spawned": rep["graph"]["signals_spawned"],
                "edges": rep["graph"]["edges_preview"][:70],
            },
            "confidence": rep["confidence"],
            "entity_drift": rep["entity_drift"]["findings"],
            "lookalikes": rep["entity_drift"]["lookalike_warnings"],
            "value_conflicts": rep["value_conflicts"][:20],
            "pinboard": {
                "mandatory_checks": rep["pinboard"]["mandatory_checks"],
                "pinned_items": [
                    {
                        "rank": p["rank"],
                        "entry_id": p["entry_id"],
                        "score": p["score"],
                        "category": p["category"],
                        "document": p["document"],
                        "content": p["content"][:220],
                    }
                    for p in rep["pinboard"]["pinned_items"][:16]
                ],
            },
        })
    return compact


_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='8' fill='%230b1020'/><circle cx='10' cy='10' r='4' fill='%2360a5fa'/><circle cx='22' cy='10' r='4' fill='%2334d399'/><circle cx='16' cy='22' r='4' fill='%23f87171'/><path d='M10 10L22 10L16 22Z' fill='none' stroke='%2398a6cc' stroke-width='2'/></svg>" />
<title>Blackboard Weaver — Irys Stateful Swarms Reconciliation Studio</title>
<style>
:root {
  --bg: #0b1020; --surface: #121a30; --surface2: #18223d; --border: #263356;
  --text: #eef2ff; --muted: #98a6cc; --accent: #60a5fa; --accent2: #a78bfa;
  --good: #34d399; --warn: #fbbf24; --bad: #f87171;
}
* { box-sizing: border-box; }
body {
  margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg); color: var(--text); line-height: 1.45;
}
header {
  border-bottom: 1px solid var(--border); padding: 18px 24px;
  background: linear-gradient(135deg, #101936 0%, #0b1020 100%);
  position: sticky; top: 0; z-index: 20;
}
.wrap { max-width: 1220px; margin: 0 auto; }
.head-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
h1 { margin: 0; font-size: 20px; letter-spacing: -0.02em; }
.badge {
  display: inline-block; font-size: 12px; padding: 3px 9px; border-radius: 999px;
  background: rgba(96,165,250,0.14); color: var(--accent); border: 1px solid rgba(96,165,250,0.35);
}
.badge.good { background: rgba(52,211,153,0.14); color: var(--good); border-color: rgba(52,211,153,0.35); }
.badge.bad { background: rgba(248,113,113,0.14); color: var(--bad); border-color: rgba(248,113,113,0.35); }
.badge.warn { background: rgba(251,191,36,0.14); color: var(--warn); border-color: rgba(251,191,36,0.35); }
.sub { color: var(--muted); font-size: 13px; margin-top: 4px; }
main { padding: 20px 24px 48px; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-bottom: 18px; }
.card {
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px;
}
.kpi-label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
.kpi-val { font-size: 24px; font-weight: 700; margin-top: 4px; font-variant-numeric: tabular-nums; }
.kpi-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
.toolbar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-bottom: 16px;
}
select, button, textarea {
  background: var(--surface2); color: var(--text); border: 1px solid var(--border);
  border-radius: 8px; padding: 8px 12px; font-size: 13px; font-family: inherit;
}
button { cursor: pointer; font-weight: 600; transition: 0.15s border-color; }
button:hover { border-color: var(--accent); }
button.active { background: var(--accent); color: #061024; border-color: var(--accent); }
.tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; overflow-x: auto; }
.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 14px; }
.hidden { display: none; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { color: var(--muted); font-weight: 600; font-size: 12px; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: #c7d2fe; }
.bar-row { display: grid; grid-template-columns: 150px 1fr 78px; align-items: center; gap: 10px; margin: 9px 0; font-size: 12px; }
.bar-track { background: var(--surface2); border-radius: 6px; height: 14px; overflow: hidden; position: relative; }
.bar-fill { height: 100%; border-radius: 6px; transition: width 0.35s ease; }
.finding {
  border: 1px solid var(--border); background: var(--surface2); border-radius: 10px;
  padding: 12px 14px; margin-bottom: 10px;
}
.finding.critical { border-left: 4px solid var(--bad); }
.finding.high { border-left: 4px solid var(--warn); }
.finding.guard { border-left: 4px solid var(--accent2); }
canvas { width: 100%; height: 390px; background: #080d1a; border: 1px solid var(--border); border-radius: 10px; display: block; }
.legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--muted); margin-top: 8px; }
.dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-right: 5px; vertical-align: middle; }
.dropzone {
  border: 2px dashed var(--border); border-radius: 12px; padding: 20px; text-align: center;
  background: var(--surface2); cursor: pointer;
}
.dropzone:hover { border-color: var(--accent); }
.pill-rescued { color: var(--good); font-weight: 700; }
.pill-rule { color: var(--accent); font-weight: 700; }
.pill-miss { color: var(--muted); font-weight: 700; }
footer { text-align: center; color: var(--muted); font-size: 12px; margin-top: 32px; }
</style>
</head>
<body>
<header>
  <div class="wrap head-row">
    <div>
      <h1>Blackboard Weaver <span class="badge">bb-weaver v0.1</span> <span class="badge good">Zero API Keys</span></h1>
      <div class="sub">Deterministic graph resurrection, ID repair, entity-drift reconciliation &amp; synthesis-survival pinning for Irys Stateful Swarms &amp; <code>@iqidis/blackboard-mcp</code></div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
      <span class="badge">Synthetic F1: 1.000 (0 FP)</span>
      <span class="badge good">6,428 Real Harvey LAB Entries</span>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="kpis" id="global-kpis"></section>

  <div class="card" style="margin-bottom:16px;">
    <div class="toolbar">
      <label style="font-size:13px;color:var(--muted);">Inspect Real Snapshot:</label>
      <select id="taskSelect" aria-label="Select Harvey LAB snapshot"></select>
      <span id="taskMeta" class="sub" style="margin:0;"></span>
    </div>
    <div class="tabs" id="tabs">
      <button class="active" data-tab="overview">Overview &amp; Health</button>
      <button data-tab="drift">Entity Drift &amp; Lookalikes</button>
      <button data-tab="conflicts">Value Conflicts</button>
      <button data-tab="graph">Woven Graph Explorer</button>
      <button data-tab="confidence">Confidence Calibration</button>
      <button data-tab="rescue">Near-Miss Rescue (15 Fails)</button>
      <button data-tab="live">Live JSON Auditor</button>
    </div>

    <div id="tab-overview"></div>
    <div id="tab-drift" class="hidden"></div>
    <div id="tab-conflicts" class="hidden"></div>
    <div id="tab-graph" class="hidden">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <div class="sub" style="margin:0;">Force-styled snapshot of newly resurrected cross-reference edges (click any node to inspect details).</div>
        <button id="relayoutBtn">Re-layout</button>
      </div>
      <canvas id="graphCanvas" width="1120" height="390"></canvas>
      <div class="legend">
        <span><i class="dot" style="background:#34d399;"></i>supports (corroboration)</span>
        <span><i class="dot" style="background:#f87171;"></i>contradicts (value conflict)</span>
        <span><i class="dot" style="background:#fbbf24;"></i>entity_drift (name variance)</span>
      </div>
      <div id="nodeInspector" class="finding" style="margin-top:10px;font-size:13px;">Click a node or edge cluster in the canvas to inspect its ID and cross-reference role.</div>
    </div>
    <div id="tab-confidence" class="hidden"></div>
    <div id="tab-rescue" class="hidden"></div>
    <div id="tab-live" class="hidden">
      <div class="dropzone" id="dropzone">
        <strong>Drop an Irys snapshot or <code>@iqidis/blackboard-mcp</code> <code>state.json</code> here</strong>
        <div class="sub">Runs 100% locally in your browser — nothing leaves your device.</div>
        <input id="fileInput" type="file" accept=".json" style="margin-top:10px;" />
      </div>
      <div id="liveResult" style="margin-top:14px;"></div>
    </div>
  </div>

  <footer>Built for <strong>IRYS Presents Prove &amp; Build</strong> (Challenge 02) · MIT License · Data source: <code>dl1683/irys-stateful-swarms</code> (MIT)</footer>
</main>

<script id="DATA" type="application/json">__PAYLOAD__</script>
<script>
const DATA = JSON.parse(document.getElementById('DATA').textContent);
const taskSelect = document.getElementById('taskSelect');
let currentTask = DATA.tasks[0];
let activeTab = 'overview';
let graphNodes = [], graphEdges = [];

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}

function renderGlobalKPIs() {
  const t = DATA.totals;
  const items = [
    ['Entries Audited', t.total_entries_before.toLocaleString(), `-${t.total_dupes_collapsed} exact dupes merged`, 'var(--accent)'],
    ['ID Collisions Fixed', t.total_collisions_repaired.toLocaleString(), '4 / 6 real snapshots corrupted', 'var(--bad)'],
    ['Contradict Edges', `0 → +${t.total_contradicts_added}`, `plus +${t.total_supports_added} supports`, 'var(--good)'],
    ['Entity Drift Caught', String(t.total_drift_clusters), `+${t.total_lookalike_guards} lookalike guards`, 'var(--warn)'],
    ['Avg Flat Conf ≥ 0.9', `${t.avg_conf_ge_90_before_pct}% → ${t.avg_conf_ge_90_after_pct}%`, 'evidence-calibrated spread', 'var(--accent2)'],
    ['Avg Health Score', `${t.avg_health_before} → ${t.avg_health_after}`, `${t.total_runtime_ms}ms total runtime`, 'var(--good)'],
  ];
  document.getElementById('global-kpis').innerHTML = items.map(([l,v,s,c]) =>
    `<div class="card"><div class="kpi-label">${esc(l)}</div><div class="kpi-val" style="color:${c}">${esc(v)}</div><div class="kpi-sub">${esc(s)}</div></div>`
  ).join('');
}

function populateTasks() {
  taskSelect.innerHTML = DATA.tasks.map((t, i) =>
    `<option value="${i}">${esc(t.task)} — ${esc(t.official_score)}</option>`
  ).join('');
  taskSelect.addEventListener('change', () => {
    currentTask = DATA.tasks[Number(taskSelect.value)];
    renderAllTabs();
  });
}

function renderOverview() {
  const t = currentTask;
  const dBefore = t.health_before.dimensions;
  const dAfter = t.health_after.dimensions;
  const dims = [
    ['ID Integrity', dBefore.id_integrity, dAfter.id_integrity],
    ['Graph Connectivity', dBefore.graph_connectivity, dAfter.graph_connectivity],
    ['Entity/Value Reconcile', dBefore.reconciliation, dAfter.reconciliation],
    ['Confidence Calibration', dBefore.confidence_calibration, dAfter.confidence_calibration],
    ['Synthesis Readiness', dBefore.synthesis_readiness, dAfter.synthesis_readiness],
  ];
  document.getElementById('taskMeta').textContent =
    `Schema: ${t.schema} · ${t.runtime_ms}ms · Official score: ${t.official_score}`;

  const remaps = t.id_repair.sample_remaps || [];
  document.getElementById('tab-overview').innerHTML = `
    <div class="grid2">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <strong>5-Dimension Health Score (0–20 each)</strong>
          <span><span class="badge bad">${t.health_before.overall}</span> → <span class="badge good">${t.health_after.overall}</span></span>
        </div>
        ${dims.map(([name, b, a]) => `
          <div class="bar-row">
            <span>${esc(name)}</span>
            <div>
              <div class="bar-track" style="height:8px;margin-bottom:3px;" title="Before: ${b}/20">
                <div class="bar-fill" style="width:${(b/20)*100}%;background:var(--bad);"></div>
              </div>
              <div class="bar-track" style="height:8px;" title="After: ${a}/20">
                <div class="bar-fill" style="width:${(a/20)*100}%;background:var(--good);"></div>
              </div>
            </div>
            <span style="text-align:right;font-variant-numeric:tabular-nums;">${b} → <strong>${a}</strong></span>
          </div>`).join('')}
      </div>
      <div class="card">
        <strong>Structural Repair Summary</strong>
        <table>
          <tr><th>Metric</th><th>Before</th><th>After</th></tr>
          <tr><td>Unique Entry IDs</td><td>${t.id_repair.unique_ids_before} / ${t.id_repair.total_entries_before}</td><td><strong>${t.id_repair.total_entries_after} / ${t.id_repair.total_entries_after}</strong></td></tr>
          <tr><td>ID Collisions Repaired</td><td>${t.id_repair.collided_entries_remapped}</td><td><strong>0</strong></td></tr>
          <tr><td>Exact Dupes Collapsed</td><td>${t.id_repair.exact_duplicates_collapsed}</td><td><strong>0</strong> (+${t.id_repair.sources_merged} sources merged)</td></tr>
          <tr><td>Support Edge Refs</td><td>${t.graph.supports_before}</td><td><strong>+${t.graph.supports_added}</strong></td></tr>
          <tr><td>Contradict Edge Refs</td><td>${t.graph.contradicts_before}</td><td><strong>+${t.graph.contradicts_added}</strong></td></tr>
          <tr><td>Reconciliation Signals Spawned</td><td>0</td><td><strong>+${t.graph.signals_spawned}</strong></td></tr>
        </table>
      </div>
    </div>
    ${remaps.length ? `
      <div class="card" style="margin-top:14px;">
        <strong>Sample Repaired ID Collisions</strong> <span class="sub">(preserving original ID in <code>weaver_legacy_id</code>)</span>
        <table>
          <tr><th>Old ID</th><th>New ID</th><th>Source Document</th><th>Entry Preview</th></tr>
          ${remaps.slice(0,5).map(r => `<tr><td><code>${esc(r.old_id)}</code></td><td><code>${esc(r.new_id)}</code></td><td><code>${esc(r.document)}</code></td><td>${esc(r.preview)}…</td></tr>`).join('')}
        </table>
      </div>` : ''}
  `;
}

function renderDrift() {
  const t = currentTask;
  const drifts = t.entity_drift || [];
  const looks = t.lookalikes || [];
  document.getElementById('tab-drift').innerHTML = `
    <h3 style="margin:0 0 10px;font-size:15px;">Detected Entity-Name Drift Clusters (${drifts.length})</h3>
    ${drifts.length ? drifts.map(f => `
      <div class="finding ${esc(f.severity)}">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;">
          <strong>${esc(f.canonical_name)}</strong>
          <span><span class="badge ${f.severity==='critical'?'bad':'warn'}">${esc(f.severity.toUpperCase())}</span> <span class="badge">${esc(f.kind)}</span></span>
        </div>
        <div style="margin:6px 0;font-size:13px;">${esc(f.explanation)}</div>
        ${f.shared_identifiers?.length ? `<div class="sub">Shared Hard IDs: ${f.shared_identifiers.map(id => `<code>${esc(id)}</code>`).join(' · ')}</div>` : ''}
        <div class="sub" style="margin-top:4px;">${esc(f.legal_note)}</div>
      </div>`).join('') : '<div class="sub">No cross-document entity drift detected in this snapshot.</div>'}
    <h3 style="margin:18px 0 10px;font-size:15px;">Lookalike False-Positive Guards (${looks.length}) — Kept SEPARATE</h3>
    ${looks.length ? looks.map(l => `
      <div class="finding guard">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;">
          <strong>${esc(l.canonical_name)}</strong>
          <span class="badge">Similarity ${(l.similarity*100).toFixed(1)}% · DO NOT MERGE</span>
        </div>
        <div style="margin:6px 0;font-size:13px;">${esc(l.explanation)}</div>
        <div class="sub">${esc(l.legal_note)}</div>
      </div>`).join('') : '<div class="sub">No lookalike false-positive traps flagged in this snapshot.</div>'}
  `;
}

function renderConflicts() {
  const vcs = currentTask.value_conflicts || [];
  document.getElementById('tab-conflicts').innerHTML = vcs.length ? `
    <p class="sub" style="margin-top:0;">Window-scoped (±55 chars), temporal-filing aware (multi-year 10-K evolution excluded), and owner/target scoped for equity stakes.</p>
    <table>
      <tr><th>Severity</th><th>Slot</th><th>Document A</th><th>Document B</th><th>Delta</th></tr>
      ${vcs.map(v => `
        <tr>
          <td><span class="badge ${v.severity==='critical'?'bad':v.severity==='high'?'warn':''}">${esc(v.severity.toUpperCase())}</span></td>
          <td><code>${esc(v.slot)}</code></td>
          <td><strong>${esc(v.value_a)}</strong><div class="sub"><code>${esc(v.doc_a)}</code> (${esc(v.entry_a)})</div></td>
          <td><strong>${esc(v.value_b)}</strong><div class="sub"><code>${esc(v.doc_b)}</code> (${esc(v.entry_b)})</div></td>
          <td>${(v.rel_delta*100).toFixed(0)}%</td>
        </tr>`).join('')}
    </table>
  ` : '<div class="sub">Zero cross-document value conflicts flagged in this snapshot (multi-year evolutions and complementary 51%/49% splits are cleanly ignored).</div>';
}

function layoutAndDrawGraph() {
  const canvas = document.getElementById('graphCanvas');
  const ctx = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);
  const edges = currentTask.graph.edges || [];
  if (!edges.length) {
    ctx.fillStyle = '#98a6cc'; ctx.font = '14px sans-serif';
    ctx.fillText('No preview edges available.', 24, 40);
    return;
  }
  const nodeMap = new Map();
  edges.forEach(e => {
    [e.source, e.target].forEach(id => {
      if (!nodeMap.has(id)) {
        nodeMap.set(id, { id, deg: 0, kinds: new Set(), labels: [] });
      }
      const n = nodeMap.get(id);
      n.deg++; n.kinds.add(e.kind); n.labels.push(e.label);
    });
  });
  graphNodes = Array.from(nodeMap.values());
  graphEdges = edges;
  // Deterministic circular + radial cluster layout
  graphNodes.forEach((n, i) => {
    const isConflict = n.kinds.has('contradicts') || n.kinds.has('entity_drift');
    const r = isConflict ? 105 + (i % 3) * 18 : 155 + (i % 4) * 12;
    const angle = (i / Math.max(1, graphNodes.length)) * Math.PI * 2 + (Math.random() - 0.5) * 0.08;
    n.x = W / 2 + Math.cos(angle) * r * 1.9;
    n.y = H / 2 + Math.sin(angle) * r * 0.92;
  });
  // Light spring relaxation (18 steps)
  for (let step = 0; step < 18; step++) {
    graphEdges.forEach(e => {
      const a = nodeMap.get(e.source), b = nodeMap.get(e.target);
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
      const target = e.kind === 'supports' ? 88 : 115;
      const pull = (d - target) * 0.03;
      a.x += (dx / d) * pull; a.y += (dy / d) * pull;
      b.x -= (dx / d) * pull; b.y -= (dy / d) * pull;
    });
    graphNodes.forEach(n => {
      n.x = Math.max(36, Math.min(W - 36, n.x));
      n.y = Math.max(28, Math.min(H - 28, n.y));
    });
  }
  const color = k => k === 'contradicts' ? '#f87171' : k === 'entity_drift' ? '#fbbf24' : '#34d399';
  graphEdges.forEach(e => {
    const a = nodeMap.get(e.source), b = nodeMap.get(e.target);
    ctx.strokeStyle = color(e.kind);
    ctx.globalAlpha = e.kind === 'supports' ? 0.55 : 0.92;
    ctx.lineWidth = e.kind === 'supports' ? 1.4 : 2.6;
    ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
  });
  ctx.globalAlpha = 1;
  graphNodes.forEach(n => {
    const fill = n.kinds.has('contradicts') ? '#f87171' : n.kinds.has('entity_drift') ? '#fbbf24' : '#60a5fa';
    const rad = Math.min(11, 5 + n.deg * 1.1);
    ctx.beginPath(); ctx.arc(n.x, n.y, rad, 0, Math.PI * 2);
    ctx.fillStyle = fill; ctx.fill();
    ctx.strokeStyle = '#080d1a'; ctx.lineWidth = 1.5; ctx.stroke();
    if (n.kinds.has('contradicts') || n.kinds.has('entity_drift') || n.deg >= 2) {
      ctx.fillStyle = '#eef2ff'; ctx.font = '11px ui-monospace, monospace';
      ctx.fillText(n.id, n.x + rad + 4, n.y + 4);
    }
  });
}

document.getElementById('graphCanvas').addEventListener('click', ev => {
  const c = ev.currentTarget, rect = c.getBoundingClientRect();
  const x = (ev.clientX - rect.left) * (c.width / rect.width);
  const y = (ev.clientY - rect.top) * (c.height / rect.height);
  const hit = graphNodes.find(n => Math.hypot(n.x - x, n.y - y) < 16);
  const box = document.getElementById('nodeInspector');
  if (!hit) { box.textContent = 'No node at that spot — try clicking directly on a colored circle.'; return; }
  box.innerHTML = `<strong>Entry <code>${esc(hit.id)}</code></strong> · degree ${hit.deg} · edges: ${[...hit.kinds].map(k=>`<span class="badge">${esc(k)}</span>`).join(' ')}<div class="sub" style="margin-top:6px;">${hit.labels.slice(0,4).map(esc).join(' · ')}</div>`;
});
document.getElementById('relayoutBtn').addEventListener('click', layoutAndDrawGraph);

function renderConfidence() {
  const c = currentTask.confidence;
  const keys = ['0.0-0.4', '0.4-0.6', '0.6-0.8', '0.8-0.9', '0.9-1.0'];
  const maxVal = Math.max(1, ...keys.map(k => Math.max(c.histogram_before[k]||0, c.histogram_after[k]||0)));
  document.getElementById('tab-confidence').innerHTML = `
    <p class="sub" style="margin-top:0;">Raw Irys blackboards cluster <strong>${c.ge_90_before_pct}%</strong> of entries at <code>confidence ≥ 0.90</code> (std=${c.std_before}). After evidence-based calibration, <strong>${c.ge_90_after_pct}%</strong> stay ≥ 0.90 (std=${c.std_after}).</p>
    <div class="grid2">
      <div class="card">
        <strong>Before Calibration (Flat Collapse)</strong>
        ${keys.map(k => `<div class="bar-row"><span>${k}</span><div class="bar-track"><div class="bar-fill" style="width:${((c.histogram_before[k]||0)/maxVal)*100}%;background:var(--bad);"></div></div><span style="text-align:right;">${c.histogram_before[k]||0}</span></div>`).join('')}
      </div>
      <div class="card">
        <strong>After Calibration (Evidence-Spread)</strong>
        ${keys.map(k => `<div class="bar-row"><span>${k}</span><div class="bar-track"><div class="bar-fill" style="width:${((c.histogram_after[k]||0)/maxVal)*100}%;background:var(--good);"></div></div><span style="text-align:right;">${c.histogram_after[k]||0}</span></div>`).join('')}
      </div>
    </div>
  `;
}

function renderRescue() {
  const rows = DATA.near_miss_rescue;
  const pin = currentTask.pinboard;
  document.getElementById('tab-rescue').innerHTML = `
    <p class="sub" style="margin-top:0;">Honest audit of all <strong>15 real failed criteria</strong> in <code>scores.json</code> across the 3 near-miss Harvey LAB tasks: <strong>12/15</strong> were already inside the blackboard (<strong>8</strong> rescued from BB, <strong>4</strong> not yet pinned), plus <strong>1</strong> injected by deterministic legal rule (<code>UCC §9-506(c)</code>) and <strong>2</strong> genuinely missing from raw BB (extraction gap).</p>
    <table>
      <tr><th>Task</th><th>Criterion</th><th>Failed Requirement</th><th>BB Hits</th><th>Status</th></tr>
      ${rows.map(r => {
        const cls = r.status==='RESCUED_FROM_BB' ? 'pill-rescued' : r.status==='RULE_INJECTED' ? 'pill-rule' : 'pill-miss';
        return `<tr><td><code>${esc(r.task)}</code></td><td><code>${esc(r.criterion_id)}</code></td><td>${esc(r.label)}</td><td>${r.hits_in_blackboard}</td><td class="${cls}">${esc(r.status)}</td></tr>`;
      }).join('')}
    </table>
    <div class="card" style="margin-top:16px;">
      <strong>Synthesis Survival Contract for <code>${esc(currentTask.task)}</code></strong>
      ${pin.mandatory_checks.length ? `<ul style="font-size:13px;">${pin.mandatory_checks.slice(0,8).map(c => `<li>${esc(c)}</li>`).join('')}</ul>` : ''}
      <table>
        <tr><th>#</th><th>ID</th><th>Category</th><th>Score</th><th>Pinned Fact</th></tr>
        ${pin.pinned_items.slice(0,10).map(p => `<tr><td>${p.rank}</td><td><code>${esc(p.entry_id)}</code></td><td><span class="badge">${esc(p.category)}</span></td><td>${p.score.toFixed(1)}</td><td>${esc(p.content)}…</td></tr>`).join('')}
      </table>
    </div>
  `;
}

// Lightweight client-side auditor for drag-and-drop JSON testing
function runClientAudit(jsonObj) {
  const entries = Array.isArray(jsonObj.entries) ? jsonObj.entries : [];
  const seen = new Set(); let collisions = 0, conf90 = 0, sup = 0, con = 0;
  const normSet = new Set(); let dupes = 0;
  const suffRx = /\b([A-Z][A-Za-z0-9&'\-]*(?:\s+[A-Z][A-Za-z0-9&'\-]*){1,5},?\s+(?:Inc\.?|LLC|Ltd\.?|Corp\.?|LP|LLP|AG|SA|FZE|PJSC|Limited))\b/g;
  const stems = new Map();
  entries.forEach(e => {
    const id = String(e.id || '');
    if (seen.has(id)) collisions++; else seen.add(id);
    const txt = String(e.content || '');
    const norm = txt.toLowerCase().replace(/\s+/g, ' ').trim();
    if (norm.length >= 12) { if (normSet.has(norm)) dupes++; else normSet.add(norm); }
    if (Number(e.confidence || 0) >= 0.9) conf90++;
    sup += (e.supports || e.supports_entries || []).length;
    con += (e.contradicts || e.contradicts_entries || []).length;
    let m; while ((m = suffRx.exec(txt)) !== null) {
      const name = m[1].trim();
      const stem = name.replace(/,?\s+(?:Inc\.?|LLC|Ltd\.?|Corp\.?|LP|LLP|AG|SA|FZE|PJSC|Limited)$/i, '').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
      if (stem.length >= 6) {
        if (!stems.has(stem)) stems.set(stem, new Set());
        stems.get(stem).add(name);
      }
    }
  });
  const driftPairs = [...stems.values()].filter(s => s.size >= 2).map(s => [...s].join(' vs '));
  document.getElementById('liveResult').innerHTML = `
    <div class="finding ${collisions||con===0?'critical':'high'}">
      <strong>Local Audit Complete (${entries.length.toLocaleString()} entries)</strong>
      <table>
        <tr><td>ID Collisions</td><td><strong>${collisions}</strong></td></tr>
        <tr><td>Exact Duplicate Claims</td><td><strong>${dupes}</strong></td></tr>
        <tr><td>Existing <code>supports</code> / <code>contradicts</code> refs</td><td><strong>${sup} / ${con}</strong></td></tr>
        <tr><td>Entries with <code>confidence ≥ 0.90</code></td><td><strong>${conf90} (${entries.length?(100*conf90/entries.length).toFixed(1):0}%)</strong></td></tr>
        <tr><td>Legal-Suffix Name Variants</td><td>${driftPairs.length ? driftPairs.slice(0,6).map(esc).join('<br>') : 'None detected in quick pass'}</td></tr>
      </table>
      <div class="sub" style="margin-top:8px;">Run full 5-pass weaving + hard-ID anchoring + MCP tools via <code>python3 -m bb_weaver.cli weave your_file.json -o woven.json</code></div>
    </div>`;
}

document.getElementById('fileInput').addEventListener('change', ev => {
  const f = ev.target.files[0]; if (!f) return;
  f.text().then(txt => { try { runClientAudit(JSON.parse(txt)); } catch (e) { document.getElementById('liveResult').textContent = 'Invalid JSON: ' + e.message; } });
});
const dz = document.getElementById('dropzone');
dz.addEventListener('dragover', e => e.preventDefault());
dz.addEventListener('drop', e => {
  e.preventDefault(); const f = e.dataTransfer.files[0]; if (!f) return;
  f.text().then(txt => { try { runClientAudit(JSON.parse(txt)); } catch (err) { document.getElementById('liveResult').textContent = 'Invalid JSON: ' + err.message; } });
});

document.getElementById('tabs').addEventListener('click', ev => {
  const btn = ev.target.closest('button[data-tab]'); if (!btn) return;
  activeTab = btn.dataset.tab;
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('active', b === btn));
  ['overview','drift','conflicts','graph','confidence','rescue','live'].forEach(t =>
    document.getElementById('tab-' + t).classList.toggle('hidden', t !== activeTab)
  );
  if (activeTab === 'graph') layoutAndDrawGraph();
});

function renderAllTabs() {
  renderOverview(); renderDrift(); renderConflicts(); renderConfidence(); renderRescue();
  if (activeTab === 'graph') layoutAndDrawGraph();
}

renderGlobalKPIs();
populateTasks();
renderAllTabs();
</script>
</body>
</html>
"""


def generate_studio_html(results_path: str | Path, output_path: str | Path) -> Path:
    results = json.loads(Path(results_path).read_text(encoding="utf-8"))
    compact = build_compact_payload(results)
    payload_str = json.dumps(compact, separators=(",", ":")).replace("</script>", "<\\/script>")
    html = _HTML_TEMPLATE.replace("__PAYLOAD__", payload_str)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent.parent
    out = generate_studio_html(root / "benchmarks" / "results.json", root / "docs" / "index.html")
    print(f"Generated {out} ({out.stat().st_size:,} bytes)")
