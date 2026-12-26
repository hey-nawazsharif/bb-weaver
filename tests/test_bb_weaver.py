"""Unit, fault-injection, MCP integration & real Harvey LAB tests for bb-weaver."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bb_weaver.mcp_server import handle_request
from bb_weaver.models import detect_schema, load_blackboard_file
from bb_weaver.pipeline import WeaveOptions, audit_blackboard, weave_blackboard

REF_EXAMPLES = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "df8390af-11ca-4556-88e2-8f7bede0db73/scratch/ref/irys-stateful-swarms/examples"
)


class TestBlackboardWeaverUnit(unittest.TestCase):
    def test_schema_detection_and_native_mcp_preservation(self) -> None:
        mcp_bb = {
            "blackboard_id": "bb_test_01",
            "next_entry_num": 3,
            "documents": [],
            "entries": [
                {
                    "id": "e1",
                    "type": "observation",
                    "content": "Annual administrative agent fee is $150,000.",
                    "source": {"document": "commitment.docx", "section": "Fees", "evidence": ""},
                    "confidence": 0.95,
                    "status": "active",
                    "created_by": "worker_a",
                    "supports_entries": [],
                    "contradicts_entries": [],
                    "supersedes_entries": [],
                },
                {
                    "id": "e2",
                    "type": "observation",
                    "content": "Draft Section 2.06 sets agency fee at $50,000.",
                    "source": {"document": "draft.docx", "section": "2.06", "evidence": ""},
                    "confidence": 0.95,
                    "status": "active",
                    "created_by": "worker_b",
                    "supports_entries": [],
                    "contradicts_entries": [],
                    "supersedes_entries": [],
                },
            ],
            "signals": [],
        }
        self.assertEqual(detect_schema(mcp_bb), "blackboard_mcp")
        woven, rep = weave_blackboard(mcp_bb)
        self.assertEqual(rep["schema"], "blackboard_mcp")
        self.assertEqual(rep["graph"]["contradicts_added"], 2)
        # Native MCP key names preserved
        self.assertIn("e2", woven["entries"][0]["contradicts_entries"])
        self.assertIn("e1", woven["entries"][1]["contradicts_entries"])
        self.assertNotIn("contradicts", woven["entries"][0])
        self.assertEqual(woven["entries"][0]["status"], "disputed")
        self.assertLessEqual(woven["entries"][0]["confidence"], 0.45)

    def test_id_collision_repair_and_deduplication(self) -> None:
        bb = {
            "documents": [],
            "entries": [
                {"id": "e1", "type": "observation", "content": "Facility amount is $350,000,000 senior secured.", "source": {"document": "a.docx"}, "confidence": 0.95, "status": "active"},
                {"id": "e1", "type": "observation", "content": "Facility amount is $350,000,000 senior secured.", "source": {"document": "b.docx"}, "confidence": 0.95, "status": "active"},
                {"id": "e1", "type": "observation", "content": "Borrower jurisdiction is Delaware.", "source": {"document": "c.docx"}, "confidence": 0.9, "status": "active"},
                {"id": "e10", "type": "analysis", "content": "Collateral package covers substantially all assets.", "source": {"document": "a.docx"}, "confidence": 0.9, "status": "active", "supports": ["e1"]},
            ],
            "signals": [],
        }
        woven, rep = weave_blackboard(bb, WeaveOptions(deduplicate=True))
        ids = [e["id"] for e in woven["entries"]]
        self.assertEqual(len(ids), len(set(ids)), "All IDs must be unique after repair")
        self.assertEqual(rep["id_repair"]["collided_entries_remapped"], 2)
        self.assertEqual(rep["id_repair"]["exact_duplicates_collapsed"], 1)
        self.assertEqual(rep["id_repair"]["sources_merged"], 1)
        # Merged document attribution kept on surviving canonical entry
        self.assertIn("a.docx", woven["entries"][0]["source"]["document"])
        self.assertIn("b.docx", woven["entries"][0]["source"]["document"])
        # Remapped collision kept legacy_id audit trail
        delaware = [e for e in woven["entries"] if "Delaware" in e["content"]][0]
        self.assertEqual(delaware["weaver_legacy_id"], "e1")
        self.assertEqual(delaware["id"], "e12")

    def test_entity_drift_and_lookalike_guard(self) -> None:
        bb = {
            "documents": [
                {"name": "lc.docx", "structural_profile": {"key_entities": ["Zenith Petrochemical Industries LLC"]}},
                {"name": "inv.docx", "structural_profile": {"key_entities": ["Zenith Petrochem Industries LLC"]}},
            ],
            "entries": [
                {"id": "e1", "type": "observation", "content": "Beneficiary: Zenith Petrochemical Industries LLC, JAFZA-2019-08771", "source": {"document": "lc.docx"}, "confidence": 0.95, "status": "active"},
                {"id": "e2", "type": "observation", "content": "Seller: Zenith Petrochem Industries LLC, JAFZA-2019-08771", "source": {"document": "inv.docx"}, "confidence": 0.95, "status": "active"},
                {"id": "e3", "type": "observation", "content": "Fuzzy sanctions hit: Zenith Petroleum Industries FZE", "source": {"document": "screen.docx"}, "confidence": 0.95, "status": "active"},
            ],
            "signals": [],
        }
        rep = audit_blackboard(bb)
        self.assertEqual(len(rep["entity_drift"]), 1)
        self.assertEqual(rep["entity_drift"][0]["severity"], "critical")
        self.assertIn("jafza_license:JAFZA-2019-08771", rep["entity_drift"][0]["shared_identifiers"])
        self.assertGreaterEqual(len(rep["lookalike_warnings"]), 1)

    def test_mcp_stdio_and_cli_integration(self) -> None:
        bb = {
            "blackboard_id": "bb_mcp_smoke",
            "documents": [],
            "entries": [
                {"id": "e1", "type": "observation", "content": "Proposed divestiture period is 9 months.", "source": {"document": "prop.docx"}, "confidence": 0.98, "status": "active"},
                {"id": "e2", "type": "observation", "content": "Precedent divestiture period was 12 months.", "source": {"document": "prec.docx"}, "confidence": 0.98, "status": "active"},
            ],
            "signals": [],
        }
        with tempfile.TemporaryDirectory() as td:
            in_path = Path(td) / "state.json"
            in_path.write_text(json.dumps(bb), encoding="utf-8")

            init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "bb-weaver-mcp")
            list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            tool_names = [t["name"] for t in list_resp["result"]["tools"]]
            self.assertIn("weaver_audit", tool_names)
            self.assertIn("weaver_reconcile", tool_names)

            call_resp = handle_request({
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "weaver_value_conflicts", "arguments": {"path": str(in_path)}},
            })
            conflicts = json.loads(call_resp["result"]["content"][0]["text"])
            self.assertEqual(len(conflicts), 1)
            self.assertEqual(conflicts[0]["slot"], "divestiture_period")

            # CLI strict mode should return exit code 2 on critical conflict
            proc = subprocess.run(
                [sys.executable, "-m", "bb_weaver.cli", "audit", str(in_path), "--strict"],
                cwd=str(ROOT),
                env={"PYTHONPATH": str(ROOT / "src")},
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 2)

    @unittest.skipUnless(REF_EXAMPLES.exists(), "Reference Irys examples not mounted")
    def test_real_harvey_lab_regressions(self) -> None:
        # 1. Credit agreement: 1,203 ID collisions fully repaired
        ca, sc = load_blackboard_file(REF_EXAMPLES / "compare-credit-agreement-to-commitment-letter/swarm/blackboard_iter_12_final.json")
        woven_ca, rep_ca = weave_blackboard(ca, WeaveOptions(), sc)
        self.assertEqual(rep_ca["id_repair"]["collided_entries_remapped"], 1203)
        ca_ids = [e["id"] for e in woven_ca["entries"]]
        self.assertEqual(len(ca_ids), len(set(ca_ids)))
        self.assertGreater(rep_ca["graph"]["contradicts_added"], 0)

        # 2. Sanctions entity extraction: Zenith Petrochem <-> Zenith Petrochemical + Petroleum guard
        tx, sc2 = load_blackboard_file(REF_EXAMPLES / "extract-transaction-entity-details/swarm/blackboard_iter_12_final.json")
        _, rep_tx = weave_blackboard(tx, WeaveOptions(), sc2)
        self.assertTrue(
            any("Zenith Petrochem Industries LLC" in f["variants"] and "Zenith Petrochemical Industries LLC" in f["variants"]
                for f in rep_tx["entity_drift"]["findings"])
        )
        self.assertTrue(
            any("Zenith Petroleum Industries FZE" in lw["variants"] for lw in rep_tx["entity_drift"]["lookalike_warnings"])
        )

        # 3. Lien extraction: Pinnacle Industrial Solutions, Inc <-> Pinnacle Industrial Solutions + Services guard
        ln, sc3 = load_blackboard_file(REF_EXAMPLES / "extract-lien-and-debt-information/swarm/blackboard_iter_12_final.json")
        _, rep_ln = weave_blackboard(ln, WeaveOptions(), sc3)
        self.assertTrue(
            any("ein:34-2187650" in f["shared_identifiers"] and "org_id:2187650" in f["shared_identifiers"]
                for f in rep_ln["entity_drift"]["findings"])
        )
        self.assertTrue(
            any("Pinnacle Industrial Services, Inc" in lw["variants"] for lw in rep_ln["entity_drift"]["lookalike_warnings"])
        )


if __name__ == "__main__":
    unittest.main()
