"""Regression tests for isolated Revenue publishing."""

import runpy
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
VERIFY = runpy.run_path(str(ROOT / "containers/revenue-azure/audit.py"))["verify"]
LOCK = "fastapi==1\nuvicorn==2\ntyping-extensions==3"
IMAGE = [
    ("production-agent-harness", "0.1.0"),
    ("production-agent-revenue-integrity", "0.1.0"),
    ("FastAPI", "1"),
    ("uvicorn", "2"),
    ("typing_extensions", "3"),
]


def test_exact_runtime_inventory():
    VERIFY(LOCK, IMAGE)


@pytest.mark.parametrize(
    ("lock", "installed"),
    [
        (LOCK, IMAGE[1:]),
        (LOCK, IMAGE[:-1]),
        (LOCK, IMAGE + [("other", "1")]),
        (LOCK, IMAGE + [("fastapi", "1")]),
        (LOCK.replace("==2", "==5"), IMAGE),
        (LOCK + "\norjson==1", IMAGE + [("orjson", "1")]),
        ("", []),
    ],
)
def test_drift_blocks_publication(lock, installed):
    with pytest.raises(ValueError):
        VERIFY(lock, installed)


def test_independent_gates_and_publish_order():
    workflows = ROOT / ".github/workflows"
    jobs = yaml.safe_load((workflows / "ci.yml").read_text())["jobs"]
    assert set(jobs["gate"]["needs"]) == {"quality", "postgres", "dependencies", "secrets", "pr"}
    assert set(jobs["revenue"]["needs"]) == {"quality", "postgres", "secrets", "pr"}
    assert jobs["revenue"]["permissions"] == {"contents": "read"}
    publisher = yaml.safe_load((workflows / "revenue-azure-image.yml").read_text())["jobs"][
        "publish"
    ]
    assert "refs/heads/main" in publisher["if"]
    commands = "\n".join(step.get("run", "") for step in publisher["steps"])
    assert 'test "$SOURCE_SHA" = "$GITHUB_SHA"' in commands
    assert jobs["revenue"]["name"] in commands
    assert (
        commands.index("audit.py") < commands.index("docker login") < commands.index("docker push")
    )


def test_full_image_scan_blocks_on_failure(monkeypatch):
    calls = []

    def checked(command, *, check):
        assert check
        calls.append(command)
        if command[1] == "run":
            mount = command[command.index("--volume") + 1]
            assert mount.endswith(":/scan:ro")
            owner = Path(mount.removesuffix(":/scan:ro")).stat()
            assert command[command.index("--user") + 1] == f"{owner.st_uid}:{owner.st_gid}"
            assert command[command.index("--cap-drop") + 1] == "ALL"
            assert command[command.index("--cache-dir") + 1].startswith("/tmp/")
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", checked)
    with pytest.raises(subprocess.CalledProcessError):
        runpy.run_path(str(ROOT / "containers/revenue-azure/audit.py"))["scan_image"]("test:sha")
    save, scan = calls
    assert save[-1] == "test:sha"
    assert scan[scan.index("--severity") + 1] == "HIGH,CRITICAL"
    assert scan[scan.index("--exit-code") + 1] == "1"
    assert "--ignore-unfixed" not in scan and "--skip-db-update" not in scan
    assert "docker.sock" not in " ".join(scan)
