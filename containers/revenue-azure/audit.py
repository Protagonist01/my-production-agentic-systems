"""Verify the third-party Revenue web lock against the shipped Linux image."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

APP = "production-agent-revenue-integrity"
WORKSPACE = {APP, "production-agent-harness"}
INVENTORY = """
import importlib.metadata as md, json, os, sys
if os.getuid() != 65532 or sys.platform != "linux":
    raise RuntimeError("unexpected runtime")
print(json.dumps([[dist.name, dist.version] for dist in md.distributions()]))
"""


def verify(requirements, installed):
    expected = {}
    for line in requirements.splitlines():
        req = Requirement(line)
        if req.marker and not req.marker.evaluate():
            continue
        name = canonicalize_name(req.name)
        if name in expected:
            raise ValueError("duplicate lock entry")
        expected[name] = str(req.specifier)
    actual = {}
    for package, version in installed:
        name = canonicalize_name(package)
        if name in actual:
            raise ValueError("duplicate installed package")
        actual[name] = "==" + version
    if not WORKSPACE <= actual.keys() or not {"uvicorn", "fastapi"} <= expected.keys():
        raise ValueError("missing Revenue web dependencies")
    if "orjson" in actual or {k: v for k, v in actual.items() if k not in WORKSPACE} != expected:
        raise ValueError("Revenue image differs from the approved web dependency boundary")


def audit(image):
    if sys.platform != "linux":
        raise RuntimeError("run on the Linux release runner for matching platform markers")
    export = [
        "uv",
        "export",
        "--locked",
        "--no-default-groups",
        "--package",
        APP,
        "--extra",
        "web",
        "--no-emit-workspace",
        "--no-header",
        "--no-annotate",
    ]
    with tempfile.TemporaryDirectory() as tmp:
        lock = Path(tmp) / "web.txt"
        lock.write_bytes(subprocess.check_output(export))
        requirements = subprocess.check_output([*export, "--no-hashes"], text=True)
        installed = subprocess.check_output(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--cap-drop",
                "ALL",
                "--read-only",
                "--entrypoint",
                "/app/.venv/bin/python",
                image,
                "-c",
                INVENTORY,
            ]
        )
        verify(requirements, json.loads(installed))
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "--requirement",
                str(lock),
                "--require-hashes",
                "--disable-pip",
                "--strict",
                "--progress-spinner",
                "off",
            ],
            check=True,
        )


if __name__ == "__main__":
    audit(sys.argv[1])
