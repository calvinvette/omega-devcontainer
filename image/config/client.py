"""Router credentials for interactive agents. Only loopback sessions receive temporary keys."""

import argparse
import contextlib
import fcntl
import getpass
import http.client
import json
import os
import re
import secrets
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode, urlsplit

STATE = Path.home() / ".omega"
PROFILE = STATE / "router.json"
TOOLS = Path("/opt/omega/tools/node_modules/.bin")
AGENTS = ("copilot", "codex", "claude", "opencode", "pi")
CLIENT = "omega-llm-cli"


class Error(Exception):
    pass


def endpoint(url):
    if not isinstance(url, str) or not url or any(c.isspace() for c in url) or "\\" in url:
        raise Error("Supply an HTTPS router origin or a loopback URL.")
    v = urlsplit(url)
    if not v.hostname or v.username is not None or v.query or v.fragment or v.port == 0:
        raise Error("An endpoint must not include user information, query or fragment.")
    if v.scheme != "https" and (
        v.scheme != "http" or v.hostname not in ("localhost", "127.0.0.1", "::1")
    ):
        raise Error("Plain HTTP is allowed only on loopback.")
    return url.rstrip("/")


def connection(origin):
    v = urlsplit(endpoint(origin))
    if v.scheme == "https":
        return http.client.HTTPSConnection(
            v.hostname, v.port, timeout=185, context=ssl.create_default_context()
        )
    return http.client.HTTPConnection(v.hostname, v.port, timeout=185)


def request(base, method, path, data=None, headers=None):
    with contextlib.closing(connection(base)) as conn:
        conn.request(method, urlsplit(base).path + path, data, headers or {})
        resp = conn.getresponse()
        if 300 <= resp.status < 400:
            raise Error("Endpoint redirected. Check the configured URL.")
        return resp.status, json.loads(resp.read(2 * 1024 * 1024))


def oauth(issuer, suffix, **data):
    url = "/protocol/openid-connect/" + suffix
    return request(
        issuer,
        "POST",
        url,
        urlencode({"client_id": CLIENT, **data}),
        {"Content-Type": "application/x-www-form-urlencoded"},
    )


def tokens(reply):
    if not reply.get("access_token") or not reply.get("refresh_token"):
        raise Error("Identity did not issue a renewable session.")
    return dict(
        access=reply["access_token"],
        refresh=reply["refresh_token"],
        expires=int(time.time()) + int(reply["expires_in"]),
    )


def device(issuer):
    status, flow = oauth(issuer, "auth/device", scope="openid")
    if status != 200:
        raise Error("Device sign-in unavailable. Check the issuer and client.")
    verify = endpoint(flow["verification_uri"])
    if urlsplit(verify)[:2] != urlsplit(issuer)[:2]:
        raise Error("Unexpected verification origin.")
    print("Open", verify, "and enter", flow["user_code"], file=sys.stderr, flush=True)
    deadline = time.monotonic() + min(int(flow["expires_in"]), 900)
    interval = max(int(flow.get("interval", 5)), 1)
    while time.monotonic() + interval < deadline:
        time.sleep(interval)
        status, data = oauth(
            issuer,
            "token",
            grant_type="urn:ietf:params:oauth:grant-type:device_code",
            device_code=flow["device_code"],
        )
        if status == 200:
            return tokens(data)
        if data.get("error") == "slow_down":
            interval += 5
        elif data.get("error") != "authorization_pending":
            break
    raise Error("Device approval expired or was denied.")


@contextlib.contextmanager
def lock():
    STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (STATE / "session.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def save(cfg):
    with tempfile.NamedTemporaryFile(dir=STATE, mode="w", delete=False) as handle:
        json.dump(cfg, handle)
    os.replace(handle.name, PROFILE)


def load():
    if not PROFILE.exists():
        raise Error(
            "Run omega-ai login or omega-ai setup first. No default provider was contacted."
        )
    if PROFILE.stat().st_mode & 0o077 or PROFILE.is_symlink():
        raise Error("Router profile must be private. Check ~/.omega/router.json.")
    return json.loads(PROFILE.read_text())


def access(cfg):
    with lock():
        stored = load()
        if stored["session"] != cfg["session"]:
            raise Error("The profile has changed. Restart the agent.")
        if stored.get("key"):
            return stored["key"]
        if time.time() + 30 >= stored["expires"]:
            status, reply = oauth(
                stored["issuer"],
                "token",
                grant_type="refresh_token",
                refresh_token=stored["refresh"],
            )
            if status != 200:
                raise Error("Session expired. Run omega-ai login.")
            stored.update(tokens(reply))
            save(stored)
        return stored["access"]


def models(cfg, key):
    status, result = request(
        cfg["url"], "GET", "/v1/models", headers={"Authorization": "Bearer " + key}
    )
    if status != 200:
        raise Error(f"Router discovery failed (HTTP {status}).")
    return result["data"]


def pick(cfg, key):
    for row in models(cfg, key):
        if row["id"] == cfg["model"]:
            cfg["max_output"] = min(cfg["context"], int(row.get("max_output_tokens", 4096)))
            return row.get("apis", [])
    raise Error("Model unavailable. Check the model alias and your Omega role.")


def configure(args):
    url = endpoint(args.url)
    if url.endswith("/v1"):
        url = url[:-3]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", args.model):
        raise Error("Specify a router model alias.")
    if not 512 <= args.context <= 10_000_000:
        raise Error("Invalid context size.")
    cfg = dict(url=url, model=args.model, context=args.context, session=secrets.token_hex(16))
    if args.cmd == "login":
        cfg["issuer"] = endpoint(args.issuer)
        cfg.update(device(cfg["issuer"]))
        key = cfg["access"]
    else:
        key = (sys.stdin.readline() if args.key_stdin else getpass.getpass("Router key: ")).strip()
        if not key.startswith("omk_"):
            raise Error("Use a service key issued by the router.")
        cfg["key"] = key
    apis = pick(cfg, key)
    with lock():
        save(cfg)
    print("Configured", cfg["model"], "for", ", ".join(apis))


def logout():
    with lock():
        if not PROFILE.exists():
            return
        cfg = load()
        PROFILE.unlink()
    if "refresh" in cfg:
        with contextlib.closing(connection(cfg["issuer"])) as conn:
            conn.request(
                "POST",
                urlsplit(cfg["issuer"]).path + "/protocol/openid-connect/revoke",
                urlencode(
                    dict(client_id=CLIENT, token=cfg["refresh"], token_type_hint="refresh_token")
                ),
                {"Content-Type": "application/x-www-form-urlencoded"},
            )
            if conn.getresponse().status != 200:
                raise Error("Profile removed. Sign out of Omega to end the remote session.")
    else:
        print("Local key removed. Revoke the key on the router if it is no longer needed.")


def handler(cfg, ticket):
    class Session(BaseHTTPRequestHandler):
        # HTTP/1.0 close framing also works for streamed SSE bodies with no known size.
        timeout = 30

        def log_message(self, *args):
            pass

        def call(self):
            supplied = self.headers.get("Authorization", "").removeprefix(
                "Bearer "
            ) or self.headers.get("x-api-key", "")
            if not secrets.compare_digest(supplied.encode(), ticket.encode()):
                self.send_error(401)
                return
            path = self.path.split("?", 1)[0]
            if (self.command, path) not in {
                ("GET", "/v1/models"),
                ("POST", "/v1/responses"),
                ("POST", "/v1/chat/completions"),
                ("POST", "/v1/messages"),
            }:
                self.send_error(404)
                return
            started = False
            try:
                size = int(self.headers.get("Content-Length", 0))
                if self.headers.get("Transfer-Encoding") or not 0 <= size <= 4194304:
                    self.send_error(413)
                    return
                data = self.rfile.read(size) if size else None
                if self.command == "POST":
                    payload = json.loads(data or b"{}")
                    if payload.get("model") != cfg["model"]:
                        self.send_error(403)
                        return
                headers = {
                    "Authorization": "Bearer " + access(cfg),
                    "Content-Type": "application/json",
                }
                for name in ("anthropic-version", "anthropic-beta"):
                    if name in self.headers:
                        headers[name] = self.headers[name]
                with contextlib.closing(connection(cfg["url"])) as conn:
                    conn.request(self.command, urlsplit(cfg["url"]).path + path, data, headers)
                    resp = conn.getresponse()
                    if 300 <= resp.status < 400:
                        raise Error("redirect")
                    self.send_response(resp.status)
                    for name in ("Content-Type", "Retry-After", "Cache-Control"):
                        if resp.getheader(name):
                            self.send_header(name, resp.getheader(name))
                    self.end_headers()
                    started = True
                    while block := resp.read1(32768):
                        self.wfile.write(block)
            except (
                OSError,
                ValueError,
                KeyError,
                AttributeError,
                http.client.HTTPException,
                Error,
            ):
                if not started:
                    self.send_error(502, "Router request failed")
            finally:
                self.close_connection = True

        do_GET = do_POST = call

    return Session


@contextlib.contextmanager
def bridge(cfg):
    ticket = secrets.token_urlsafe(32)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler(cfg, ticket)) as srv:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            yield f"http://127.0.0.1:{srv.server_port}", ticket
        finally:
            srv.shutdown()
            t.join()


def local_mcp(tool, env, flags, root):
    """Add stdio tools to this launch only, preserving user configuration."""
    command = "/usr/local/bin/omega-mcp"
    servers = {name: {"command": command, "args": [name]} for name in ("gortex", "hindsight")}
    if tool == "codex":
        for name in servers:
            flags.extend(["-c", f'mcp_servers.{name}={{command="{command}",args=["{name}"]}}'])
    elif tool == "claude":
        flags.append("--mcp-config=" + json.dumps({"mcpServers": servers}))
    elif tool == "copilot":
        local = {k: v | {"type": "local", "tools": ["*"]} for k, v in servers.items()}
        flags.extend(["--additional-mcp-config", json.dumps({"mcpServers": local})])
    elif tool == "opencode":
        config = json.loads(env["OPENCODE_CONFIG_CONTENT"])
        config["mcp"] = {k: {"type": "local", "command": [command, k]} for k in servers}
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps(config)
    elif tool == "pi":
        (root / "mcp.json").write_text(json.dumps({"mcpServers": servers}))


def environment(tool, cfg, api, base, ticket, root):
    model = cfg["model"]
    env = dict(os.environ)
    for name in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "OPENAI_BASE_URL",
        "ANTHROPIC_BASE_URL",
        "COPILOT_GITHUB_TOKEN",
        "COPILOT_PROVIDER_API_KEY",
        "GITHUB_TOKEN",
        "GH_TOKEN",
        "OPENCODE_CONFIG",
        "OPENCODE_CONFIG_CONTENT",
        "PI_API_KEY",
    ):
        env.pop(name, None)
    env.update(
        NO_PROXY="127.0.0.1,localhost,::1",
        no_proxy="127.0.0.1,localhost,::1",
        OMEGA_SESSION_TOKEN=ticket,
    )
    flags = []
    if tool == "codex":
        flags = [
            "-c",
            'model_provider="omega"',
            "-c",
            "model=" + json.dumps(model),
            "-c",
            "model_context_window=" + str(cfg["context"]),
            "-c",
            'web_search="disabled"',
            "-c",
            'model_providers.omega={name="Omega",base_url="'
            + base
            + '/v1",wire_api="responses",env_key="OMEGA_SESSION_TOKEN",supports_websockets=false}',
        ]
    elif tool == "claude":
        env.update(
            ANTHROPIC_BASE_URL=base,
            ANTHROPIC_AUTH_TOKEN=ticket,
            ANTHROPIC_MODEL=model,
            ANTHROPIC_DEFAULT_HAIKU_MODEL=model,
            ANTHROPIC_DEFAULT_SONNET_MODEL=model,
            ANTHROPIC_DEFAULT_OPUS_MODEL=model,
            CLAUDE_CODE_SUBAGENT_MODEL=model,
            CLAUDE_CODE_MAX_CONTEXT_TOKENS=str(cfg["context"]),
            CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(cfg["max_output"]),
            CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
            DISABLE_AUTOUPDATER="1",
        )
    elif tool == "copilot":
        env.update(
            COPILOT_PROVIDER_TYPE="openai",
            COPILOT_PROVIDER_BASE_URL=base + "/v1",
            COPILOT_MODEL=model,
            COPILOT_PROVIDER_API_KEY=ticket,
            COPILOT_OFFLINE="true",
        )
    elif tool == "opencode":
        package = "@ai-sdk/openai-compatible" if api == "chat/completions" else "@ai-sdk/openai"
        provider = {
            "name": "Omega",
            "npm": package,
            "options": {"baseURL": base + "/v1", "apiKey": "{env:OMEGA_SESSION_TOKEN}"},
            "models": {
                model: {
                    "name": model,
                    "limit": {"context": cfg["context"], "output": cfg["max_output"]},
                }
            },
        }
        oc = {
            "provider": {"omega": provider},
            "enabled_providers": ["omega"],
            "autoupdate": False,
            "share": "disabled",
            "model": "omega/" + model,
            "small_model": "omega/" + model,
        }
        env.update(
            OPENCODE_CONFIG_CONTENT=json.dumps(oc),
            OPENCODE_DISABLE_MODELS_FETCH="1",
            OPENCODE_DISABLE_AUTOUPDATE="1",
            OPENCODE_DISABLE_DEFAULT_PLUGINS="1",
        )
    elif tool == "pi":
        pi_api = {
            "responses": "openai-responses",
            "chat/completions": "openai-completions",
            "messages": "anthropic-messages",
        }[api]
        pi_provider = {
            "baseUrl": base + ("/v1" if api != "messages" else ""),
            "api": pi_api,
            "apiKey": "$OMEGA_SESSION_TOKEN",
            "models": [
                {
                    "id": model,
                    "name": model,
                    "contextWindow": cfg["context"],
                    "maxTokens": cfg["max_output"],
                }
            ],
        }
        (root / "models.json").write_text(json.dumps({"providers": {"omega": pi_provider}}))
        env.update(PI_CODING_AGENT_DIR=str(root), PI_SKIP_VERSION_CHECK="1")
        skills = Path.home() / ".agents/skills"
        if skills.is_dir():
            (root / "skills").symlink_to(skills, target_is_directory=True)
        flags = ["--provider", "omega", "--model", model]
    if env.get("OMEGA_MCP") == "1":
        local_mcp(tool, env, flags, root)
    return env, flags


def run(tool, args):
    if args in (["--version"], ["--help"], ["-h"], ["-v"]):
        os.execv(TOOLS / tool, [str(TOOLS / tool), *args])
    cfg = load()
    apis = pick(cfg, access(cfg))
    supported = {
        "codex": ["responses"],
        "claude": ["messages"],
        "copilot": ["chat/completions"],
        "pi": ["chat/completions", "responses", "messages"],
        "opencode": ["chat/completions", "responses"],
    }
    api = next((a for a in supported[tool] if a in apis), None)
    if not api:
        raise Error(
            f"{tool} needs {' or '.join(supported[tool])}. Select a compatible alias with omega-ai select."
        )
    with tempfile.TemporaryDirectory(prefix="omega-agent-") as temp, bridge(cfg) as (url, ticket):
        env, flags = environment(tool, cfg, api, url, ticket, Path(temp))
        return subprocess.run([str(TOOLS / tool), *flags, *args], env=env, check=False).returncode


def ask(cfg, key, prompt):
    aliases = pick(cfg, key)
    if "chat/completions" in aliases:
        api = "chat/completions"
    elif "responses" in aliases:
        api = "responses"
    else:
        api = "messages"
    body = {"model": cfg["model"]}
    if api == "responses":
        body.update(input=prompt, max_output_tokens=min(512, cfg["max_output"]))
    else:
        body.update(
            messages=[{"role": "user", "content": prompt}], max_tokens=min(512, cfg["max_output"])
        )
    status, r = request(
        cfg["url"],
        "POST",
        "/v1/" + api,
        json.dumps(body),
        {"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    if status != 200:
        raise Error(f"Router returned HTTP {status}. Check the alias, quota and provider.")
    if api == "chat/completions":
        return r["choices"][0]["message"]["content"]
    blocks = (
        [c for m in r.get("output", []) for c in m.get("content", [])]
        if api == "responses"
        else r["content"]
    )
    return "\n".join(c["text"] for c in blocks if c.get("type") in ("text", "output_text"))


def main(argv):
    os.umask(0o077)
    tool = argv[0]
    if tool in AGENTS:
        return run(tool, argv[1:])
    parser = argparse.ArgumentParser(
        prog="omega-ai", description="Connect terminal agents to the Omega LLM router."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("setup", "login"):
        p = sub.add_parser(
            name,
            help="Use a scoped router key" if name == "setup" else "Sign in via Omega Identity",
        )
        p.add_argument("--url", default=os.getenv("OMEGA_LLM_URL"), help="HTTPS router origin")
        p.add_argument("--model", default=os.getenv("OMEGA_LLM_MODEL") or "omega-local")
        p.add_argument(
            "--context", type=int, default=int(os.getenv("OMEGA_LLM_CONTEXT") or "32768")
        )
        if name == "setup":
            p.add_argument("--key-stdin", action="store_true")
        else:
            p.add_argument("--issuer", default=os.getenv("OMEGA_LLM_ISSUER"))
    sub.add_parser("models", help="List authorized aliases and compatible APIs")
    sub.add_parser("select", help="Switch model without replacing credentials").add_argument(
        "model"
    )
    sub.add_parser("logout", help="Forget the profile and revoke the login session")
    sub.add_parser("ask", help="Read a single prompt from stdin")
    args = parser.parse_args(argv[1:])
    if args.cmd in ("setup", "login"):
        configure(args)
    elif args.cmd == "logout":
        logout()
    else:
        cfg = load()
        key = access(cfg)
        if args.cmd == "select":
            cfg["model"] = args.model
            pick(cfg, key)
            with lock():
                current = load()
                if current["session"] != cfg["session"]:
                    raise Error("Profile changed, retry.")
                current["model"] = args.model
                save(current)
        elif args.cmd == "models":
            for m in models(cfg, key):
                print("*" if m["id"] == cfg["model"] else " ", m["id"], ", ".join(m["apis"]))
        else:
            prompt = sys.stdin.read(65536).strip()
            if not prompt:
                raise Error("Pipe a prompt to omega-ai ask.")
            print(ask(cfg, key, prompt))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Error as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, KeyError, ValueError, TypeError, IndexError, http.client.HTTPException) as exc:
        sys.exit(
            f"Omega client failed ({type(exc).__name__}). Check the router address, trust and session."
        )
