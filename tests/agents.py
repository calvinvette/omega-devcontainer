"""Real CLIs, disposable credentials and local model protocol fixtures. Run without external networking."""

import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KEY = "omk_" + secrets.token_hex(24)
MODEL = "omega-local"
ANSWER = "OMEGACHECK"
CALLS = []


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, content, stream=False):
        if stream:
            payload = b""
            for row in content:
                if "type" in row:
                    payload += f"event: {row['type']}\n".encode()
                payload += b"data: " + json.dumps(row).encode() + b"\n\n"
            if self.path.endswith("completions"):
                payload += b"data: [DONE]\n\n"
        else:
            payload = json.dumps(content).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if stream else "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        assert self.path == "/v1/models" and self.headers["Authorization"] == "Bearer " + KEY
        self.respond(
            {"data": [{"id": MODEL, "apis": ["chat/completions", "messages", "responses"]}]}
        )

    def do_POST(self):
        if os.environ.get("OMEGA_TEST_ROUTER"):
            assert not self.headers.get("Authorization") and not self.headers.get("x-api-key")
        else:
            assert self.headers["Authorization"] == "Bearer " + KEY
        body = json.loads(self.rfile.read(int(self.headers["Content-length"])))
        assert body["model"] == (
            "fixture-backend" if os.environ.get("OMEGA_TEST_ROUTER") else MODEL
        )
        CALLS.append(self.path)
        stream = bool(body.get("stream"))
        print(
            "  observed",
            self.path,
            "stream",
            stream,
            "budget",
            body.get(
                "max_tokens", body.get("max_output_tokens", body.get("max_completion_tokens"))
            ),
            "tools",
            sorted({str(t.get("type")) for t in body.get("tools", [])}),
            flush=True,
        )
        if self.path.endswith("messages"):
            block = {"type": "text", "text": ANSWER}
            msg = {
                "id": "msg_demo",
                "type": "message",
                "role": "assistant",
                "model": MODEL,
                "content": [block],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 4, "output_tokens": 3},
            }
            rows = [
                {"type": "message_start", "message": msg | {"content": [], "stop_reason": None}},
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "text", "text": ""},
                },
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "text_delta", "text": ANSWER},
                },
                {"type": "content_block_stop", "index": 0},
                {
                    "type": "message_delta",
                    "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                    "usage": {"output_tokens": 3},
                },
                {"type": "message_stop"},
            ]
            self.respond(rows if stream else msg, stream)
        elif self.path.endswith("responses"):
            text = {"type": "output_text", "text": ANSWER, "annotations": []}
            item = {
                "id": "msg_1",
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": [text],
            }
            result = {
                "id": "resp_1",
                "object": "response",
                "created_at": int(time.time()),
                "status": "completed",
                "output": [item],
                "model": MODEL,
                "usage": {"input_tokens": 4, "output_tokens": 3, "total_tokens": 7},
            }
            ref = {"item_id": "msg_1", "output_index": 0, "content_index": 0}
            rows = [
                {
                    "type": "response.created",
                    "response": result | {"status": "in_progress", "output": []},
                },
                {
                    "type": "response.output_item.added",
                    "output_index": 0,
                    "item": item | {"status": "in_progress", "content": []},
                },
                {"type": "response.content_part.added", **ref, "part": text | {"text": ""}},
                {"type": "response.output_text.delta", **ref, "delta": ANSWER},
                {"type": "response.output_text.done", **ref, "text": ANSWER},
                {"type": "response.content_part.done", **ref, "part": text},
                {"type": "response.output_item.done", "output_index": 0, "item": item},
                {"type": "response.completed", "response": result},
            ]
            for index, event in enumerate(rows):
                event["sequence_number"] = index
            self.respond(rows if stream else result, stream)
        else:
            base = dict(
                id="chatcmpl_1",
                object="chat.completion.chunk",
                created=int(time.time()),
                model=MODEL,
            )
            msg = dict(role="assistant", content=ANSWER)
            choices = [dict(index=0, message=msg, finish_reason="stop")]
            rows = [
                base | dict(choices=[dict(index=0, delta=msg, finish_reason=None)]),
                base | dict(choices=[dict(index=0, delta={}, finish_reason="stop")]),
            ]
            self.respond(
                rows if stream else base | dict(object="chat.completion", choices=choices), stream
            )


PROMPT = "Reply with the verification word."
COMMANDS = {
    "codex": ["exec", "--ephemeral", "--skip-git-repo-check", PROMPT],
    "copilot": [
        "--disable-builtin-mcps",
        "--disable-client-telemetry",
        "--no-custom-instructions",
        "-p",
        PROMPT,
    ],
    "claude": ["--no-session-persistence", "--tools", "", "-p", PROMPT],
    "opencode": ["run", PROMPT],
    "pi": ["--offline", "--no-session", "--no-tools", "--no-extensions", "-p", PROMPT],
}


def router_peer(origin, tmp):
    """Optional integration mode. Mount the sibling router and its dependencies on PYTHONPATH."""
    import asyncio
    import uuid

    from aiohttp import web
    from router.access import Store
    from router.policy import Policy
    from router.server import create_app

    global KEY
    store = Store(Path(tmp) / "router.sqlite")
    _, KEY = store.issue(str(uuid.uuid4()), ["llm-local"], 300)
    store.close()
    ready = threading.Event()
    result = []
    policy = Policy.parse(
        {
            "models": {
                MODEL: {
                    "apis": ["responses", "messages", "chat/completions"],
                    "model": "fixture-backend",
                    "base_url": origin + "/v1",
                    "tier": "local",
                }
            }
        },
        Path(tmp),
    )

    async def launch():
        app = create_app(policy, Path(tmp) / "router.sqlite")
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        result.append("http://127.0.0.1:" + str(runner.addresses[0][1]))
        ready.set()
        await asyncio.Event().wait()

    threading.Thread(target=asyncio.run, args=(launch(),), daemon=True).start()
    assert ready.wait(10)
    return result[0]


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as srv, tempfile.TemporaryDirectory() as tmp:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        os.chdir(tmp)
        os.environ["HOME"] = tmp
        url = f"http://127.0.0.1:{srv.server_port}"
        if os.environ.get("OMEGA_TEST_ROUTER"):
            url = router_peer(url, tmp)
        subprocess.run(
            ["omega-ai", "setup", "--url", url, "--model", MODEL, "--key-stdin"],
            text=True,
            input=KEY,
            check=True,
        )
        assert (Path(tmp) / ".omega/router.json").stat().st_mode & 0o777 == 0o600
        failures = []
        for tool in sys.argv[1:] or COMMANDS:
            CALLS.clear()
            print("Checking", tool, flush=True)
            try:
                p = subprocess.run(
                    [tool, *COMMANDS[tool]],
                    capture_output=True,
                    stdin=subprocess.DEVNULL,
                    timeout=75,
                    text=True,
                )
            except subprocess.TimeoutExpired:
                failures.append((tool, "timeout"))
                continue
            if not CALLS or p.returncode or ANSWER not in p.stdout + p.stderr:
                print((p.stderr + p.stdout).replace(KEY, "...")[-1100:], flush=True)
                failures.append((tool, p.returncode))
        subprocess.run(["omega-ai", "logout"], check=True)
        assert not (Path(tmp) / ".omega/router.json").exists()
        srv.shutdown()
        if failures:
            sys.exit(f"Failed agent checks {failures}")
        print("All requested agents reached the routed provider")


if __name__ == "__main__":
    main()
