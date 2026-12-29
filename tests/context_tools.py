"""Exercise the installed local tools from an offline, disposable Git checkout."""

import json
import subprocess
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def server(name):
    with subprocess.Popen(
        ["omega-mcp", name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    ) as process:

        def send(method, params, request_id=None):
            request = {"jsonrpc": "2.0", "method": method, "params": params}
            if request_id is not None:
                request["id"] = request_id
            print(json.dumps(request), file=process.stdin, flush=True)
            if request_id is None:
                return None
            for line in process.stdout:
                response = json.loads(line)
                if response.get("id") == request_id:
                    return response
            raise RuntimeError(f"{name} closed before answering {method}")

        try:
            hello = send(
                "initialize",
                {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "omega-smoke", "version": "1"},
                },
                1,
            )
            assert "tools" in hello["result"]["capabilities"]
            assert hello["result"]["protocolVersion"] == "2025-11-25"
            send("notifications/initialized", {})
            yield send
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        assert process.returncode == 0


def main():
    state = Path.home() / ".omega"
    db = state / "hindsight/agent-mem.db"
    assert (Path.home() / ".gortex").resolve() == state / "gortex"
    subprocess.run(["gortex", "version"], check=True)
    with server("gortex") as rpc:
        tools = rpc("tools/list", {}, 2)["result"]["tools"]
        assert {"explore", "search", "read"} <= {tool["name"] for tool in tools}

    subprocess.run(["agent-mem", "ingest", "--text", "OrchardCanary"], check=True)
    assert db.is_file() and not db.stat().st_mode & 0o077
    with server("hindsight") as rpc:
        meta = {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": {"name": "omega-smoke", "version": "1"},
            "io.modelcontextprotocol/clientCapabilities": {},
        }
        discovery = rpc("server/discover", {"_meta": meta}, 6)["result"]
        assert "2026-07-28" in discovery["supportedVersions"]
        assert discovery["resultType"] == "complete" and "protocolVersion" not in discovery
        assert discovery["_meta"]["io.modelcontextprotocol/serverInfo"]["name"]
        listing = rpc("tools/list", {"_meta": meta}, 2)["result"]
        assert listing["cacheScope"] == "private"
        tools = listing["tools"]
        for tool in tools:
            props = set(tool["inputSchema"]["properties"])
            assert not props.intersection({"db_path", "project_root", "memory_scope"})
        names = {tool["name"] for tool in tools}
        assert {"memory_search", "memory_remember", "memory_graph_query"} <= names
        assert not names.intersection({"memory_import_sync", "memory_export_sync"})
        result = rpc(
            "tools/call", {"name": "memory_search", "arguments": {"query": "OrchardCanary"}}, 3
        )["result"]
        payload = json.loads(result["content"][0]["text"])
        assert payload["db_path"] == str(db) and payload["hits"]
        blocked = {"text": "private", "db_path": str(Path.cwd() / "unexpected.db")}
        assert "error" in rpc("tools/call", {"name": "memory_remember", "arguments": blocked}, 4)
        assert not Path("unexpected.db").exists()
        assert "error" in rpc("tools/call", {"name": "memory_export_sync"}, 7)
        assert rpc("ping", {}, 8)["result"] == {}
        write = {"name": "memory_remember", "arguments": {"text": "QuarryCanary"}}
        assert not rpc("tools/call", write, 5)["result"]["isError"]
    result = subprocess.check_output(["agent-mem", "search", "--query", "QuarryCanary"])
    assert b"QuarryCanary" in result
    assert not Path(".hindsight").exists()
    print("Gortex MCP and Hindsight CLI/MCP round trip passed")


if __name__ == "__main__":
    main()
