"""The committed OpenAPI snapshot matches the code (Master Plan Section 15.4, item 7)."""

import json
from pathlib import Path

import pytest

from app.contract import REGENERATE, SNAPSHOT_PATH, main, render


def test_committed_snapshot_matches_the_code() -> None:
    assert SNAPSHOT_PATH.is_file(), f"no committed snapshot; generate it with: {REGENERATE}"
    committed = SNAPSHOT_PATH.read_text(encoding="utf-8")
    assert committed == render(), f"snapshot out of date; regenerate it with: {REGENERATE}"


def test_every_path_is_under_api_v1() -> None:
    paths = json.loads(render())["paths"]

    assert paths
    assert all(path.startswith("/api/v1/") for path in paths)


def test_operation_ids_are_unique_route_names() -> None:
    operations = [
        operation
        for path_item in json.loads(render())["paths"].values()
        for operation in path_item.values()
    ]
    ids = [operation["operationId"] for operation in operations]

    assert len(ids) == len(set(ids)), f"duplicate operationIds: {sorted(ids)}"
    assert {"health", "ready"} <= set(ids)


def test_snapshot_does_not_change_with_release_or_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baseline = render()
    monkeypatch.setenv("RELEASE_VERSION", "9.9.9")
    monkeypatch.setenv("GIT_SHA", "deadbeef")
    monkeypatch.setenv("APP_ENV", "production")

    assert render() == baseline
    assert json.loads(baseline)["info"]["version"] == "1"


def test_main_writes_the_snapshot_and_check_detects_drift(tmp_path: Path) -> None:
    out = tmp_path / "nested" / "openapi.json"

    assert main(["--check", "--out", str(out)]) == 1  # missing
    assert main(["--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == render()
    assert main(["--check", "--out", str(out)]) == 0

    out.write_text("{}\n", encoding="utf-8")
    assert main(["--check", "--out", str(out)]) == 1  # drifted
