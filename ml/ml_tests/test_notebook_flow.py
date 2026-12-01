"""The Kaggle notebook run top to bottom, twice: a first session and a resumed one.

Every code cell runs as written, except the one that clones the code from GitHub. The shell
commands and pipeline steps are replaced by fakes that check each step's arguments with the real
command parser, check that every input it reads exists, and write the files the real step would
write. So a wrong path, argument, variable or cell order fails here instead of on Kaggle.
"""

import json
import os
import shlex
import sys
import types
import zipfile
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest

import xray.train
from xray.analysis.incoming import check_and_extract
from xray.quality import measures
from xray.train import cli

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "engine_x_kaggle.ipynb"
CLONE_MARKER = "UserSecretsClient().get_secret"
INPUT_FLAGS = ("--pairs", "--split-file", "--records", "--model", "--boxes", "--csv")
INPUT_DIRS = ("--root", "--images", "--left", "--right")
# First line of the real ChestX-Ray8.csv on PhysioNet (checked on 2026-11-26).
CHEXMASK_HEADER = (
    "Image Index,Dice RCA (Mean),Dice RCA (Max),Landmarks,Left Lung,Right Lung,Heart,Height,Width\n"
)


def _code_cells() -> list[str]:
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    return ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]


def _write(path: Path, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class FakeKaggle:
    """Stands in for the GPU work and the downloads; records what ran."""

    def __init__(self, hours_per_run: float = 0.0) -> None:
        self.steps: list[str] = []
        self.trained: list[str] = []  # classifier runs, in the order they were trained
        self.clock = 0.0  # hours used in the fake session
        self.hours_per_run = hours_per_run

    def step(self, *args: str) -> None:
        parsed = cli.build_parser().parse_args(list(args))  # unknown arguments fail here
        values = dict(zip(args[1::2], args[2::2], strict=False))
        for flag in INPUT_FLAGS:
            if flag in values:
                assert Path(values[flag]).is_file(), f"{args[0]}: {flag} {values[flag]} missing"
        for flag in INPUT_DIRS:
            if flag in values:
                assert Path(values[flag]).is_dir(), f"{args[0]}: {flag} {values[flag]} missing"
        self.steps.append(str(parsed.step))
        out = Path(values.get("--out", "."))
        name = str(parsed.step)
        if name == "download-nlm":
            if parsed.dataset == "montgomery":
                base = out / "Montgomery-County-CXR-Set" / "MontgomerySet"
                for folder in ("CXR_png", "ManualMask/leftMask", "ManualMask/rightMask"):
                    _write(base / folder / "MCUCXR_0001_0.png")
            else:
                _write(out / "Shenzhen-Hospital-CXR-Set" / "CXR_png" / "CHNCXR_0001_1.png")
        elif name == "tbx11k-splits":
            for file in ("splits.tsv", "boxes.json"):
                _write(out / file)
            _write(out / "splits.json", '{"counts": {}}')
            removed: dict[str, list[str]] = {
                "removed": [],
                "conflicts": [],
                "matching_shenzhen_or_montgomery": [],
            }
            _write(out / "removed.json", json.dumps(removed))
        elif name == "external-split":
            _write(out / f"{parsed.dataset}.tsv")
        elif name == "chexmask-pairs":
            _write(out / "pairs.tsv")
        elif name == "seg-train":
            _write(out / "unet.pt")
        elif name == "seg-eval":
            _write(out / "seg_eval.json", '{"target_met": true}')
        elif name == "seg-predict":
            _write(out / "records.json")
        elif name == "partition-source":
            _write(out)
        elif name == "combine-sources":
            for file in ("splits.tsv", "records.json"):
                _write(out / file)
        elif name == "cls-train":
            _write(out / "model.pt")
            _write(out / "run.json", "{}")
            self.trained.append(out.name)
            self.clock += self.hours_per_run
        elif name == "cls-predict":
            out.parent.mkdir(parents=True, exist_ok=True)
            np.savez(out, x=np.zeros(1))
        elif name == "quality-measures":
            _write(out, measures.render([]))
        else:
            raise AssertionError(f"unexpected step {name}")

    def sh(self, command: str, hint: str = "") -> None:
        words = shlex.split(command)
        if words[:2] == ["pip", "install"] or words[0] == "du":
            assert "&&" not in words or words[0] == "du", command
            return
        if words[0] == "gdown":
            target = Path(words[words.index("-O") + 1])
            with zipfile.ZipFile(target, "w") as archive:
                for name in ("lists/TBX11K_train.txt", "imgs/tb/tb0001.png", "annotations/a.json"):
                    archive.writestr(f"TBX11K/{name}", "x")
            return
        if words[0] == "unzip":
            source, target = Path(words[words.index("-o") + 1]), Path(words[words.index("-d") + 1])
            with zipfile.ZipFile(source) as archive:
                archive.extractall(target)
            source.unlink()
            return
        if words[0] == "wget":
            _write(Path(words[words.index("-O") + 1]), CHEXMASK_HEADER)
            return
        raise AssertionError(f"unexpected shell command: {command}")


def _run_notebook(
    tmp: Path,
    inputs: Path,
    fake: FakeKaggle,
    monkeypatch: pytest.MonkeyPatch,
    timed: bool = False,
) -> dict[str, object]:
    secrets = types.ModuleType("kaggle_secrets")
    monkeypatch.setattr(secrets, "UserSecretsClient", object, raising=False)  # clone cell skipped
    loops = types.ModuleType("xray.train.loops")
    monkeypatch.setattr(loops, "environment", lambda: {"device": "Tesla T4"}, raising=False)
    monkeypatch.setitem(sys.modules, "kaggle_secrets", secrets)
    monkeypatch.setitem(sys.modules, "xray.train.loops", loops)
    # Where PyTorch is installed the real module may already hang on the package: replace it too.
    monkeypatch.setattr(xray.train, "loops", loops, raising=False)
    monkeypatch.setattr(os, "symlink", lambda source, link: _write(Path(link), str(source)))

    namespace: dict[str, object] = {"__name__": "notebook"}
    cells = _code_cells()
    exec(cells[0], namespace)  # our own notebook cells: running them is the test
    namespace.update(
        WORK=str(tmp / "working"), DATA=str(tmp / "scratch"), INPUT=str(inputs), NIH_MIN_IMAGES=1
    )
    if timed:  # section 5's time budget reads the fake session clock
        namespace["hours_used"] = lambda: fake.clock
    (tmp / "working").mkdir(parents=True, exist_ok=True)
    for cell in cells[1:]:
        if CLONE_MARKER in cell and "def sh" not in cell:
            continue  # the GitHub clone: the code under test is already importable here
        exec(cell, namespace)  # our own notebook cells: running them is the test
        if "def step" in cell:  # keep the real helpers' definitions, but use the fakes
            real: dict[str, Callable[..., object]] = {}
            for name in ("sh", "step"):
                helper = namespace[name]
                assert callable(helper), name
                real[name] = helper
            namespace["real"] = real
            namespace.update(sh=fake.sh, step=fake.step)
    return namespace


PROTOCOL_ORDER = [
    f"{backbone}-{mode}-{seed}"
    for backbone, seeds in (
        ("densenet121", (13, 42, 2027, 7, 99)),
        ("efficientnet_b0", (13, 42, 2027)),
        ("mobilenet_v3_large", (13, 42, 2027)),
    )
    for mode in ("crop", "full")
    for seed in seeds
]


def _nih(inputs: Path) -> None:
    for i in range(2):
        _write(inputs / "datasets" / "nih" / "data" / "images_001" / "images" / f"{i}.png")


def test_first_session_then_a_resumed_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = tmp_path / "input"
    _nih(inputs)
    first = FakeKaggle()

    namespace = _run_notebook(tmp_path / "s1", inputs, first, monkeypatch)

    assert namespace["RESUMED"] is False
    assert first.steps == [
        "download-nlm",
        "download-nlm",
        "tbx11k-splits",
        "external-split",
        "external-split",
        "chexmask-pairs",
        "seg-train",
        "seg-eval",
        "seg-predict",
    ]  # the first session trains no classifier, so it stays well inside Kaggle's 12 hours
    work = tmp_path / "s1" / "working"
    assert (work / "carry" / "tbx11k.tar").is_file() and not (work / "runs").exists()

    # Kaggle keeps /kaggle/working as the version's output; attached, it appears under input.
    def save_and_attach(session: str, name: str) -> None:
        (inputs / "notebooks" / name).mkdir(parents=True)
        os.replace(tmp_path / session / "working", inputs / "notebooks" / name / "lungguard")

    save_and_attach("s1", "v1")
    second = FakeKaggle()
    resumed = _run_notebook(tmp_path / "s2", inputs, second, monkeypatch)

    assert resumed["RESUMED"] is True
    # Only classifiers, every protocol run in order (the fake runs take no time); then section
    # 5b: the selection images' quality measures and the 5 DenseNet-121 crop runs' training split.
    assert (
        second.steps
        == ["cls-train", "cls-predict", "cls-predict"] * 22
        + ["quality-measures"]
        + ["cls-predict"] * 5
    )
    assert second.trained == PROTOCOL_ORDER
    work2 = tmp_path / "s2" / "working"
    assert sorted(p.parent.name for p in (work2 / "runs").glob("*/train.npz")) == sorted(
        PROTOCOL_ORDER[:5]
    )
    # Section 6: one zip of every run's scores, which check-incoming accepts (no weights inside).
    packed = check_and_extract(work2 / "results" / "lungguard_runs.zip", tmp_path / "incoming")
    assert packed.runs == sorted(PROTOCOL_ORDER) and packed.missing == []
    assert packed.files == 66 + 5 + 1 and packed.quality == ["quality/selection.tsv"]
    assert (tmp_path / "incoming" / "quality" / "selection.tsv").is_file()
    assert not list((tmp_path / "incoming").rglob("model.pt"))
    assert str(resumed["TBX11K"]).startswith(str(tmp_path / "s2" / "scratch"))
    run = tmp_path / "s2" / "working" / "runs" / "densenet121-crop-13"
    assert (run / "calibration.npz").is_file()
    assert (tmp_path / "s2" / "working" / "carry" / "manifest.json").is_file()

    # Next session: only the newest version is attached; nothing is trained or measured twice.
    (inputs / "notebooks" / "v1").rename(tmp_path / "old-version-detached")
    save_and_attach("s2", "v2")
    third = FakeKaggle()
    _run_notebook(tmp_path / "s3", inputs, third, monkeypatch)
    assert third.steps == []


def test_the_real_helpers_show_output_and_stop_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    inputs = tmp_path / "input"
    _nih(inputs)
    namespace = _run_notebook(tmp_path / "s", inputs, FakeKaggle(), monkeypatch)
    real = namespace["real"]
    assert isinstance(real, dict)

    real["sh"](f'"{sys.executable}" -c "print(42)"')
    assert "42" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="check the token"):
        real["sh"](f'"{sys.executable}" -c "raise SystemExit(3)"', hint="check the token")


def test_each_session_trains_only_the_runs_that_fit_in_the_time_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = tmp_path / "input"
    _nih(inputs)
    _run_notebook(tmp_path / "s1", inputs, FakeKaggle(), monkeypatch)
    (inputs / "notebooks" / "v1").mkdir(parents=True)
    os.replace(tmp_path / "s1" / "working", inputs / "notebooks" / "v1" / "lungguard")

    # 1.6 h per run (the first DenseNet-121 run on Kaggle): the first estimate is 2.0 h x 1.15,
    # then 1.6 h x 1.15 = 1.84 h; the 7th run would start at 9.6 h and end after 11 h.
    second = FakeKaggle(hours_per_run=1.6)
    namespace = _run_notebook(tmp_path / "s2", inputs, second, monkeypatch, timed=True)

    assert second.trained == PROTOCOL_ORDER[:6]
    assert namespace["TIME_BUDGET_H"] == 11.0
    # 9.6 h used: section 5b still fits (measures, and the 5 finished DenseNet-121 crop runs).
    assert second.steps[-6:] == ["quality-measures"] + ["cls-predict"] * 5

    # The next session picks up exactly where this one stopped.
    (inputs / "notebooks" / "v1").rename(tmp_path / "v1-detached")
    (inputs / "notebooks" / "v2").mkdir(parents=True)
    os.replace(tmp_path / "s2" / "working", inputs / "notebooks" / "v2" / "lungguard")
    third = FakeKaggle(hours_per_run=1.6)
    _run_notebook(tmp_path / "s3", inputs, third, monkeypatch, timed=True)

    assert third.trained == PROTOCOL_ORDER[6:12]


def test_quality_gate_inputs_wait_when_the_session_is_nearly_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = tmp_path / "input"
    _nih(inputs)
    _run_notebook(tmp_path / "s1", inputs, FakeKaggle(), monkeypatch)
    (inputs / "notebooks" / "v1").mkdir(parents=True)
    os.replace(tmp_path / "s1" / "working", inputs / "notebooks" / "v1" / "lungguard")

    late = FakeKaggle(hours_per_run=1.6)
    late.clock = 10.0  # the first run's estimate (2.3 h) no longer fits: nothing is trained

    _run_notebook(tmp_path / "s2", inputs, late, monkeypatch, timed=True)
    assert late.steps == ["quality-measures"]  # 10.0 h < 11.5 h; no run is finished yet

    later = FakeKaggle()
    later.clock = 11.6
    (inputs / "notebooks" / "v1").rename(tmp_path / "v1-detached")
    (inputs / "notebooks" / "v2").mkdir(parents=True)
    os.replace(tmp_path / "s2" / "working", inputs / "notebooks" / "v2" / "lungguard")
    _run_notebook(tmp_path / "s3", inputs, later, monkeypatch, timed=True)
    assert later.steps == []


def test_test_sets_are_scored_only_by_code_holding_the_frozen_points(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = tmp_path / "input"
    _nih(inputs)
    _run_notebook(tmp_path / "s1", inputs, FakeKaggle(), monkeypatch)
    (inputs / "notebooks" / "v1").mkdir(parents=True)
    os.replace(tmp_path / "s1" / "working", inputs / "notebooks" / "v1" / "lungguard")
    trained = FakeKaggle()
    _run_notebook(tmp_path / "s2", inputs, trained, monkeypatch)
    assert "seg-predict" not in trained.steps  # no frozen points in this code: nothing scored
    (inputs / "notebooks" / "v1").rename(tmp_path / "v1-detached")
    (inputs / "notebooks" / "v2").mkdir(parents=True)
    os.replace(tmp_path / "s2" / "working", inputs / "notebooks" / "v2" / "lungguard")

    # The next session runs code whose tag contains the committed frozen points.
    _write(
        tmp_path / "s3" / "scratch" / "repo" / "ml" / "results" / "frozen" / "densenet121-crop.json"
    )
    scoring = FakeKaggle()
    _run_notebook(tmp_path / "s3", inputs, scoring, monkeypatch)

    assert scoring.steps == ["seg-predict"] * 2 + ["cls-predict"] * (22 * 3)
    work = tmp_path / "s3" / "working"
    for run in PROTOCOL_ORDER:
        for name in ("internal_test", "shenzhen", "montgomery"):
            assert (work / "runs" / run / f"{name}.npz").is_file(), (run, name)
    packed = check_and_extract(work / "results" / "lungguard_runs.zip", tmp_path / "incoming")
    assert packed.files == 66 + 5 + 1 + 22 * 3


P1B_ORDER = [
    f"{fold}-{arm}-{seed}"
    for arm in ("B", "C", "D")
    for fold in ("F-S", "F-M", "F-all")
    for seed in (13, 42, 2027)
]


def test_paper1b_trains_after_paper1_only_with_the_frozen_protocol(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    inputs = tmp_path / "input"
    _nih(inputs)

    def save_and_attach(session: str, name: str) -> None:
        for old in (inputs / "notebooks").glob("*"):
            old.rename(tmp_path / f"detached-{old.name}")
        (inputs / "notebooks" / name).mkdir(parents=True)
        os.replace(tmp_path / session / "working", inputs / "notebooks" / name / "lungguard")

    _run_notebook(tmp_path / "s1", inputs, FakeKaggle(), monkeypatch)
    save_and_attach("s1", "v1")
    paper1 = FakeKaggle()
    _run_notebook(tmp_path / "s2", inputs, paper1, monkeypatch)
    assert not any(step in paper1.steps for step in ("partition-source", "combine-sources"))
    save_and_attach("s2", "v2")

    # Code holding protocol 1b v1: the folds are built, then the 27 runs in protocol order.
    _write(tmp_path / "s3" / "scratch" / "repo" / "ml" / "protocols" / "paper1b_protocol_v1.md")
    p1b = FakeKaggle()
    namespace = _run_notebook(tmp_path / "s3", inputs, p1b, monkeypatch)

    assert p1b.steps[:7] == ["seg-predict", "partition-source"] * 2 + ["combine-sources"] * 3
    assert p1b.steps[7:] == ["cls-train", "cls-predict", "cls-predict"] * 27
    assert p1b.trained == P1B_ORDER
    work = tmp_path / "s3" / "working"
    fold = json.loads((work / "p1b" / "folds" / "F-S" / "fold.json").read_text(encoding="utf-8"))
    assert [(s["name"], s["prefix"], s["zone_labels"]) for s in fold["sources"]] == [
        ("tbx11k", "tbx11k", True),
        ("montgomery", "nlm", False),
    ]
    assert namespace["p1b_remaining"] == []
    with zipfile.ZipFile(work / "results" / "lungguard_p1b_runs.zip") as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["protocol"] == "paper1b-protocol-v1"
        assert manifest["runs"] == sorted(P1B_ORDER)
        assert not [n for n in archive.namelist() if n.endswith("model.pt")]
        assert "folds/F-all/fold.json" in archive.namelist()

    # The next session carries the lung records, folds and runs: nothing is done twice.
    save_and_attach("s3", "v3")
    _write(tmp_path / "s4" / "scratch" / "repo" / "ml" / "protocols" / "paper1b_protocol_v1.md")
    again = FakeKaggle()
    _run_notebook(tmp_path / "s4", inputs, again, monkeypatch)
    assert again.steps == []
