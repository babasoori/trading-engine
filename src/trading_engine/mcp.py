"""Expose the synthetic replay tools over local MCP stdio."""

import json
import sys

from .simulation_tools import SimulationTools, TOOLS


PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")


def error_response(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def handle_request(request, tools):
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        return error_response(None, -32600, "Invalid request")
    if "id" not in request:
        return None
    request_id = request["id"]
    params = request.get("params", {})
    if not isinstance(params, dict):
        return error_response(request_id, -32602, "Expected object parameters")

    match request.get("method"):
        case "initialize":
            client_version = params.get("protocolVersion")
            version = client_version if client_version in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
            result = {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "trading-engine", "version": "0.1.0"},
                "instructions": (
                    "These tools operate on synthetic simulation fixtures. "
                    "Use replay to start the demo, then inspect_event to explain a numbered event."
                ),
            }
        case "ping":
            result = {}
        case "tools/list":
            result = {"tools": TOOLS}
        case "tools/call":
            try:
                value = tools.call(params.get("name"), params.get("arguments", {}))
                result = {"content": [{"type": "text", "text": json.dumps(value)}]}
            except ValueError as exc:
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        case _:
            return error_response(request_id, -32601, "Method not found")

    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def serve(input_stream=None, output_stream=None):
    input_stream = sys.stdin if input_stream is None else input_stream
    output_stream = sys.stdout if output_stream is None else output_stream
    tools = SimulationTools()
    for line in input_stream:
        try:
            request = json.loads(line)
            response = handle_request(request, tools)
        except json.JSONDecodeError:
            response = error_response(None, -32700, "Parse error")
        if response is not None:
            print(json.dumps(response), file=output_stream, flush=True)
