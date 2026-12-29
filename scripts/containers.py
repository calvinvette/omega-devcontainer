#!/usr/bin/env python3
"""Run the configured engine directly with an argument list."""

import argparse
import os
import shutil
import subprocess

from settings import ROOT, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "run", "tag", "push", "smoke"])
    action = parser.parse_args().action
    cfg = settings()
    engine, image = cfg["ENGINE"], cfg["IMAGE"]
    if not shutil.which(engine):
        parser.error("Install the selected container engine or set ENGINE=podman or ENGINE=docker")

    def call(*args):
        subprocess.run([engine, *args], cwd=ROOT, check=True)  # noqa: S603

    if action == "build":
        if not (ROOT / "Dockerfile").is_file():
            parser.error("Expected a checkout containing Dockerfile")
        call("build", "-t", image, ".")
        return
    if action in ("tag", "push"):
        remote = os.getenv("REMOTE_IMAGE", "")
        if (
            not remote
            or remote.startswith("-")
            or "/" not in remote
            or ":" not in remote.split("/")[-1]
        ):
            parser.error("Set REMOTE_IMAGE to the approved registry/repository:tag")
        if action == "push":
            call("push", remote)
        else:
            call("tag", image, remote)
        return
    userns = ["--userns=keep-id"] if engine == "podman" and os.getuid() != 0 else []
    run = ["run", "--rm", *userns]
    if action == "smoke":
        args = [*run, "--network=none", "-v", f"{ROOT}/tests:/smoke:ro", image]
        call(*args, "bash", "/smoke/toolchain.sh")
        call(*args, "python3", "-B", "/smoke/agents.py")
        return
    tty = ["-it"] if os.isatty(0) else ["-i"]
    call(
        *run,
        *tty,
        "-v",
        f"{ROOT}:/workspaces/omega-devcontainer:rw",
        "-w",
        "/workspaces/omega-devcontainer",
        image,
        "bash",
    )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as failure:
        raise SystemExit(failure.returncode) from None
