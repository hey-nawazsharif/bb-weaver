"""Zero-dependency stdio JSON-RPC 2.0 MCP server for Blackboard Weaver.

Drop alongside `@iqidis/blackboard-mcp` in `.mcp.json` or `~/.codex/config.toml`
to give Claude Code / Codex deterministic ID repair, entity-drift detection,
cross-document conflict weaving, and Synthesis-Survival Pinboards with zero
LLM API calls.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .models import load_blackboard_file
from .pipeline import WeaveOptions, audit_blackboard, weave_blackboard

PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "weaver_audit",
        "description": "Audit an Irys Stateful Swarms snapshot or @iqidis/blackboard-mcp state.json for ID collisions, dead cross-reference graphs, flat confidence, entity-name drift, lookalike traps, and unlinked cross-document value conflicts.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path to blackboard JSON file"}},
            "required": ["path"],
        },
    },
    {
        "name": "weaver_reconcile",
        "description": "Run all 5 deterministic bb-weaver passes (ID repair, dedupe, entity drift, value conflicts, graph weaving & confidence calibration) and optionally write the repaired blackboard JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to input blackboard JSON"},
                "output_path": {"type": "string", "description": "Optional path to write woven JSON"},
                "deduplicate": {"type": "boolean", "default": True},
                "pinboard_budget": {"type": "integer", "default": 35},
            },
            "required": ["path"],
        },
    },
    {
        "name": "weaver_entity_drift",
        "description": "Detect cross-document legal-name drift (omitted suffixes like Inc./LLC, abbreviations like Petrochem vs Petrochemical) and separate distinct high-similarity lookalike entities.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path to blackboard JSON file"}},
            "required": ["path"],
        },
    },
    {
        "name": "weaver_value_conflicts",
        "description": "Find unlinked cross-document monetary, percentage, and duration discrepancies anchored to the same commercial/legal slot.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Path to blackboard JSON file"}},
            "required": ["path"],
        },
    },
    {
        "name": "weaver_pinboard",
        "description": "Generate the Synthesis Survival Contract markdown pinning rare high-risk facts, statutory citations, exact timelines, conflicts, and entity drift before final report synthesis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to blackboard JSON file"},
                "budget": {"type": "integer", "default": 30},
            },
            "required": ["path"],
        },
    },
]


def _handle_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    path = args.get("path")
    if not path or not isinstance(path, str):
        return {"isError": True, "content": [{"type": "text", "text": "Missing required string parameter 'path'."}]}
    if not Path(path).is_file():
        return {"isError": True, "content": [{"type": "text", "text": f"File not found: {path}"}]}

    data, schema = load_blackboard_file(path)

    if name == "weaver_audit":
        rep = audit_blackboard(data, schema)
        return {"content": [{"type": "text", "text": json.dumps(rep, indent=2)}]}

    if name == "weaver_entity_drift":
        rep = audit_blackboard(data, schema)
        payload = {
            "entity_drift": rep["entity_drift"],
            "lookalike_warnings": rep["lookalike_warnings"],
        }
        return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}

    if name == "weaver_value_conflicts":
        rep = audit_blackboard(data, schema)
        return {"content": [{"type": "text", "text": json.dumps(rep["value_conflicts"], indent=2)}]}

    if name == "weaver_pinboard":
        budget = int(args.get("budget", 30))
        _, rep = weave_blackboard(data, WeaveOptions(pinboard_budget=budget), schema)
        return {"content": [{"type": "text", "text": rep["pinboard_markdown"]}]}

    if name == "weaver_reconcile":
        opts = WeaveOptions(
            deduplicate=bool(args.get("deduplicate", True)),
            pinboard_budget=int(args.get("pinboard_budget", 35)),
        )
        woven, rep = weave_blackboard(data, opts, schema)
        out = args.get("output_path")
        if out and isinstance(out, str):
            out_p = Path(out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(woven, indent=2), encoding="utf-8")
            rep["output_path"] = str(out_p)
        summary = {k: v for k, v in rep.items() if k != "pinboard_markdown"}
        return {"content": [{"type": "text", "text": json.dumps(summary, indent=2)}]}

    return {"isError": True, "content": [{"type": "text", "text": f"Unknown tool: {name}"}]}


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    # Notifications have no id
    if method == "notifications/initialized" or req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "bb-weaver-mcp", "version": "0.1.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            res = _handle_tool(str(params.get("name", "")), params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": req_id, "result": res}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
            }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
