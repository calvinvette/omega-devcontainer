"""Line-delimited MCP for the pinned Hindsight server's local, project-only tools."""

import json
import sys

from hindsight_local import mcp_server  # type: ignore[import-not-found]

# Keep file import/export in the explicit CLI. Do not expose new upstream tools implicitly.
TOOLS = {
    "memory_config",
    "memory_init",
    "memory_remember",
    "memory_search",
    "memory_graph_query",
    "memory_relate",
    "memory_capture_editor_state",
    "memory_capture_debugger_state",
}
LOCATION = {"db_path", "project_root", "memory_scope"}
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def error(key, code, message):
    return {"jsonrpc": "2.0", "id": key, "error": {"code": code, "message": message}}


def discovery(payload):
    # Stateless clients distinguish discovery from initialize by the result shape.
    return {
        "resultType": "complete",
        "supportedVersions": [mcp_server.LATEST_PROTOCOL_VERSION, *PROTOCOLS],
        "_meta": {"io.modelcontextprotocol/serverInfo": payload["serverInfo"]},
        "capabilities": payload["capabilities"],
        "cacheScope": "private",
        "ttlMs": 0,
    }


def local_tools(payload):
    payload["cacheScope"] = "private"
    payload["tools"] = [tool for tool in payload["tools"] if tool["name"] in TOOLS]
    for tool in payload["tools"]:
        for name in LOCATION:
            tool["inputSchema"]["properties"].pop(name, None)


def dispatch(request):
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        return error(None, -32600, "Invalid request")
    if "id" not in request:
        return None
    key = request["id"]
    method = request.get("method")
    params = request.get("params", {})
    if not isinstance(params, dict):
        return error(key, -32602, "Expected named parameters")
    if method == "ping":
        return {"jsonrpc": "2.0", "id": key, "result": {}}
    if method == "tools/call":
        arguments = params.get("arguments", {})
        name = params.get("name")
        if not isinstance(name, str) or name not in TOOLS:
            return error(key, -32602, "Unknown local tool")
        if not isinstance(arguments, dict) or LOCATION.intersection(arguments):
            return error(key, -32602, "Use the current project's memory store")
    # The pinned server uses Content-Length framing and its own protocol versions.
    # Reuse its request handler and storage implementation, adapting only the wire format.
    result = mcp_server._handle_request(request)
    if result is None or "result" not in result:
        return result
    payload = result["result"]
    if method == "initialize":
        version = params.get("protocolVersion")
        payload["protocolVersion"] = version if version in PROTOCOLS else PROTOCOLS[0]
        payload.pop("supportedProtocolVersions", None)
    elif method == "server/discover":
        result["result"] = discovery(payload)
    elif method == "tools/list":
        local_tools(payload)
    return result


def main():
    for line in sys.stdin.buffer:
        try:
            request = json.loads(line)
        except (ValueError, RecursionError):
            reply = error(None, -32700, "Invalid JSON")
        else:
            reply = dispatch(request)
        if reply is not None:
            print(json.dumps(reply, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
