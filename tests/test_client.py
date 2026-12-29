import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from image.config import client


class Client(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        context = patch.multiple(client, STATE=self.home, PROFILE=self.home / "profile")
        context.start()
        self.addCleanup(context.stop)
        self.cfg = dict(
            url="http://127.0.0.1",
            session="sample",
            key="omk_test",
            model="local",
            context=32768,
            max_output=128,
        )

    def test_origins_and_device_verification(self):
        for address in (
            "http://lan:9000",
            "http://localhost@lan",
            "https://user@host",
            "https://host/?secret",
            "https://host/#part",
            "file:///test",
        ):
            with self.assertRaises(client.Error):
                client.endpoint(address)
        flow = {"verification_uri": "http://localhost/realms/omega/device"}
        with (
            patch.object(client, "oauth", return_value=(200, flow)),
            self.assertRaises(client.Error),
        ):
            client.device("https://localhost/realms/omega")

    def test_profile_rotation_and_permissions(self):
        with self.assertRaises(client.Error):
            client.load()
        client.save(self.cfg)
        self.assertEqual(client.PROFILE.stat().st_mode & 0o777, 0o600)
        self.assertEqual(client.access(self.cfg), "omk_test")
        client.save(self.cfg | {"session": "changed"})
        with self.assertRaises(client.Error):
            client.access(self.cfg)
        client.PROFILE.chmod(0o644)
        with self.assertRaises(client.Error):
            client.load()

    def test_renew_once_and_logout(self):
        cfg = dict(
            session="s", access="a", refresh="r", expires=0, issuer="https://id.example.test"
        )
        client.save(cfg)
        response = dict(access_token="new", refresh_token="newer", expires_in=120)
        with patch.object(client, "oauth", return_value=(200, response)) as oauth:
            self.assertEqual(client.access(cfg), "new")
            self.assertEqual(client.access(cfg), "new")
            oauth.assert_called_once()
        self.assertEqual(client.load()["refresh"], "newer")
        with patch.object(client, "connection") as conn:
            conn.return_value.getresponse.return_value.status = 200
            client.logout()
            self.assertIn("token=newer", conn.return_value.request.call_args.args[2])
        self.assertFalse(client.PROFILE.exists())

    def test_loopback_ticket_bound_to_exact_model(self):
        client.save(self.cfg)
        with client.bridge(self.cfg) as (url, ticket):
            for path, key, model, status in [
                ("models", "invalid", "local", 401),
                ("arbitrary", ticket, "local", 404),
                ("responses", ticket, "other", 403),
            ]:
                conn = client.connection(url)
                conn.request(
                    "POST",
                    "/v1/" + path,
                    json.dumps({"model": model}),
                    {"Authorization": "Bearer " + key},
                )
                with conn.getresponse() as response:
                    self.assertEqual(response.status, status)
                conn.close()

    def test_client_credentials_never_passed_as_agent_configuration(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "host-provider", "GH_TOKEN": "host-pat"}):
            for name in client.AGENTS:
                env, opts = client.environment(
                    name, self.cfg, "responses", "http://127.0.0.1:55", "ticket", self.home
                )
                self.assertNotIn("host-provider", env.values())
                self.assertNotIn("host-pat", env.values())
                self.assertEqual(env["OMEGA_SESSION_TOKEN"], "ticket")
                self.assertNotIn(self.cfg["key"], str((env, opts)))
                self.assertNotIn("ticket", str(opts))

    def test_local_mcp_is_opt_in_and_scoped_to_each_launch(self):
        command = "/usr/local/bin/omega-mcp"
        for tool in client.AGENTS:
            for enabled in (False, True):
                root = self.home / f"{tool}-{enabled}"
                root.mkdir()
                scope = {"HOME": str(self.home), "OMEGA_MCP": "1" if enabled else "0"}
                with self.subTest(tool=tool, enabled=enabled), patch.dict(os.environ, scope):
                    env, flags = client.environment(
                        tool, self.cfg, "responses", "http://127.0.0.1:55", "ticket", root
                    )
                    if not enabled:
                        self.assertNotIn(
                            command, str(flags) + env.get("OPENCODE_CONFIG_CONTENT", "")
                        )
                        self.assertFalse((root / "mcp.json").exists())
                        continue
                    if tool == "codex":
                        settings = "\n".join(f for f in flags if f.startswith("mcp_servers."))
                        servers = tomllib.loads(settings)["mcp_servers"]
                    elif tool == "opencode":
                        servers = json.loads(env["OPENCODE_CONFIG_CONTENT"])["mcp"]
                    elif tool == "pi":
                        servers = json.loads((root / "mcp.json").read_bytes())["mcpServers"]
                    elif tool == "claude":
                        servers = json.loads(flags[0].removeprefix("--mcp-config="))["mcpServers"]
                    else:
                        self.assertEqual(flags[0], "--additional-mcp-config")
                        servers = json.loads(flags[1])["mcpServers"]
                    self.assertEqual(set(servers), {"gortex", "hindsight"})
                    for name, server in servers.items():
                        args = server["command"]
                        if tool != "opencode":
                            args = [args, *server["args"]]
                        self.assertEqual(args, [command, name])
                        self.assertNotIn("ticket", str(server))

    def test_denied_api_never_spawns(self):
        client.save(self.cfg)
        with (
            patch.object(
                client, "models", return_value=[dict(id="local", apis=["chat/completions"])]
            ),
            patch.object(client.subprocess, "run") as run,
        ):
            with self.assertRaises(client.Error):
                client.run("codex", ["exec"])
            run.assert_not_called()

    def test_small_quota(self):
        with (
            patch.object(client, "pick", return_value=["responses"]),
            patch.object(client, "request", return_value=(200, {"output": []})) as send,
        ):
            client.ask(self.cfg, "key", "check")
            self.assertEqual(json.loads(send.call_args.args[3])["max_output_tokens"], 128)


class GeneratedDefinition(unittest.TestCase):
    def test_check_detects_drift_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "omega-sample"
            dest.mkdir()
            args = [sys.executable, "scripts/render.py", str(dest), "--ref", "a" * 40]
            subprocess.run(args, check=True, stdout=subprocess.DEVNULL)
            path = dest / ".devcontainer"
            self.assertIn("a" * 40, (path / "Dockerfile").read_text())
            config = json.loads((path / "devcontainer.json").read_bytes())
            self.assertEqual(config["build"]["context"], ".")
            servers = config["customizations"]["vscode"]["mcp"]["servers"]
            for name in ("gortex", "hindsight"):
                self.assertEqual(servers[name]["type"], "stdio")
                self.assertEqual(servers[name]["command"], "/usr/local/bin/omega-mcp")
                self.assertEqual(servers[name]["args"], [name])
            self.assertFalse(any("KEY" in name or "TOKEN" in name for name in config["remoteEnv"]))
            subprocess.run([*args, "--check"], check=True)
            (path / "Dockerfile").write_text("my change\n")
            for extra in ([], ["--check"]):
                result = subprocess.run([*args, *extra], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
            self.assertEqual((path / "Dockerfile").read_text(), "my change\n")
