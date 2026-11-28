"""check-incoming: the notebook's results zip is verified before anything reads it."""

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from xray.analysis import cli
from xray.analysis.incoming import check_and_extract, protocol_runs

RUN = "densenet121-crop-13"


def _zip(
    path: Path,
    files: dict[str, bytes],
    runs: list[str],
    *,
    manifest_files: dict[str, str] | None = None,
    extra: dict[str, bytes] | None = None,
) -> Path:
    manifest = {
        "protocol": "paper1-protocol-v1.4",
        "code_tag": "engine-x-code-v0.6",
        "packed_at": "2026-11-29T08:00:00+00:00",
        "runs": runs,
        "files": manifest_files
        if manifest_files is not None
        else {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        for name, data in {**files, **(extra or {})}.items():
            kept = name.startswith(("../", "quality/"))
            archive.writestr(name if kept else f"runs/{name}", data)
    return path


def _run_files(run: str = RUN) -> dict[str, bytes]:
    return {
        f"{run}/{name}": f"{run}-{name}".encode()
        for name in ("run.json", "selection.npz", "calibration.npz")
    }


def test_protocol_runs_are_the_22_in_queue_order() -> None:
    runs = protocol_runs()
    assert len(runs) == 22 and runs[0] == RUN and runs[5] == "densenet121-full-13"
    assert runs[10] == "efficientnet_b0-crop-13" and runs[-1] == "mobilenet_v3_large-full-2027"


def test_a_good_zip_is_verified_and_unpacked(tmp_path: Path) -> None:
    files = _run_files()
    out = tmp_path / "incoming"

    found = check_and_extract(_zip(tmp_path / "r.zip", files, [RUN]), out)

    assert found.runs == [RUN] and found.files == 3
    assert found.missing == protocol_runs()[1:]
    assert (out / RUN / "calibration.npz").read_bytes() == files[f"{RUN}/calibration.npz"]


def test_a_changed_file_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    files = _run_files()
    digests = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    files[f"{RUN}/selection.npz"] = b"changed after packing"
    out = tmp_path / "incoming"

    with pytest.raises(ValueError, match="SHA-256"):
        check_and_extract(_zip(tmp_path / "r.zip", files, [RUN], manifest_files=digests), out)
    assert not out.exists()


def test_files_the_manifest_does_not_list_are_refused(tmp_path: Path) -> None:
    archive = _zip(tmp_path / "r.zip", _run_files(), [RUN], extra={"../evil.py": b"x"})
    with pytest.raises(ValueError, match="disagree"):
        check_and_extract(archive, tmp_path / "incoming")


def test_unsafe_names_in_the_manifest_are_refused(tmp_path: Path) -> None:
    files = {"densenet121-crop-13/model.pt": b"weights"}
    with pytest.raises(ValueError, match="unexpected file name"):
        check_and_extract(_zip(tmp_path / "r.zip", files, [RUN]), tmp_path / "incoming")


def test_a_finished_run_needs_its_calibration_scores(tmp_path: Path) -> None:
    files = {f"{RUN}/run.json": b"{}"}
    with pytest.raises(ValueError, match="calibration"):
        check_and_extract(_zip(tmp_path / "r.zip", files, [RUN]), tmp_path / "incoming")


def test_the_command_reports_runs_and_what_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archive = _zip(tmp_path / "r.zip", _run_files(), [RUN])

    assert cli.main(["check-incoming", "--zip", str(archive), "--out", str(tmp_path / "in")]) == 0

    printed = capsys.readouterr().out
    assert "1 runs, 3 files verified (code engine-x-code-v0.6" in printed
    assert "still missing: densenet121-crop-42," in printed
    assert "quality measures: none (code before v0.8)" in printed


def test_v08_zips_bring_training_embeddings_and_quality_measures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {
        **_run_files(),
        f"{RUN}/train.npz": b"training-split embeddings",
        "quality/selection.tsv": b"image\tblur\tglare\tmask_ok\tmask_reason\n",
    }
    out = tmp_path / "in"
    archive = _zip(tmp_path / "r.zip", files, [RUN])

    assert cli.main(["check-incoming", "--zip", str(archive), "--out", str(out)]) == 0

    assert (out / RUN / "train.npz").read_bytes() == b"training-split embeddings"
    assert (out / "quality" / "selection.tsv").read_bytes().startswith(b"image\tblur")
    assert "quality measures: quality/selection.tsv" in capsys.readouterr().out


def test_quality_files_must_be_the_known_one(tmp_path: Path) -> None:
    files = {**_run_files(), "quality/../../evil.tsv": b"x"}
    with pytest.raises(ValueError, match="unexpected file name"):
        check_and_extract(_zip(tmp_path / "r.zip", files, [RUN]), tmp_path / "incoming")
