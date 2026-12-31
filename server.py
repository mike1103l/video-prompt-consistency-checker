#!/usr/bin/env python3
"""MCP server (stdio, JSON-RPC 2.0) for AI video prompt continuity checking.

Zero dependencies: the official MCP Python SDK / FastMCP was not installed in
the build environment, so this implements the MCP stdio transport directly
(initialize, tools/list, tools/call, ping). MCPize supports stdio servers via
mcpize.yaml startCommand type: stdio.
"""
from __future__ import annotations

import json
import sys

from consistency import build_anchor_sheet, check_consistency, fix_prompts

SHOTS_SCHEMA = {
    "type": "array",
    "description": "Ordered shot prompts, one string per shot (English or Chinese).",
    "items": {"type": "string"},
    "minItems": 1,
}
ANCHOR_SCHEMA = {
    "type": "object",
    "description": "Optional explicit anchor, e.g. {\"outfit_item\": [\"dress\"], \"scene\": [\"cafe\"]}. Defaults to shot 1.",
    "additionalProperties": {"type": "array", "items": {"type": "string"}},
}

TOOLS = [
    {
        "name": "check_consistency",
        "description": "Check ordered AI-video shot prompts for continuity drift (character, hairstyle/color, outfit item/color, scene, lighting, time of day, prop, posture). Returns a 0-100 score and per-shot issues with severity. Deterministic keyword rules, English + Chinese; checks prompt text, not rendered video.",
        "inputSchema": {
            "type": "object",
            "properties": {"shots": SHOTS_SCHEMA, "anchor": ANCHOR_SCHEMA},
            "required": ["shots"],
        },
    },
    {
        "name": "fix_prompts",
        "description": "Return corrected shot prompts: conflicting descriptors removed and a continuity lock clause (same character/outfit/scene/color grade) appended to every shot.",
        "inputSchema": {
            "type": "object",
            "properties": {"shots": SHOTS_SCHEMA, "anchor": ANCHOR_SCHEMA},
            "required": ["shots"],
        },
    },
    {
        "name": "build_anchor_sheet",
        "description": "Extract an anchor sheet (character, hairstyle, outfit, scene, lighting, props) from the first shot, filled by majority vote, plus a reusable lock clause.",
        "inputSchema": {
            "type": "object",
            "properties": {"shots": SHOTS_SCHEMA, "anchor": ANCHOR_SCHEMA},
            "required": ["shots"],
        },
    },
]

HANDLERS = {
    "check_consistency": check_consistency,
    "fix_prompts": fix_prompts,
    "build_anchor_sheet": build_anchor_sheet,
}


def handle(req: dict) -> dict | None:
    method = req.get("method", "")
    req_id = req.get("id")
    if method == "initialize":
        result = {
            "protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "video-prompt-consistency-checker", "version": "0.1.0"},
        }
    elif method.startswith("notifications/"):
        return None
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        params = req.get("params", {})
        name = params.get("name", "")
        args = params.get("arguments", {}) or {}
        if name not in HANDLERS:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown tool: {name}"}}
        try:
            output = HANDLERS[name](args.get("shots", []), args.get("anchor"))
            result = {"content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False, indent=2)}],
                      "isError": False}
        except Exception as exc:  # surface as tool error, never crash the server
            result = {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
