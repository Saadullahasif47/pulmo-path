"""Carrying a Kaggle session's work into the next one (xray.train.carry), on tiny folders."""

import io
import os
import tarfile
from pathlib import Path

import pytest

from xray.train import carry


def _session(root: Path) -> tuple[Path, Path]:
    data, work = root / "scratch", root / "working"
    images = data / "tbx11k_raw" / "TBX11K" / "imgs" / "tb"
    images.mkdir(parents=True)
    (images / "a.png").write_bytes(b"png")
    (data / "nlm" / "MontgomerySet" / "CXR_png").mkdir(parents=True)
    (data / "nlm" / "MontgomerySet" / "CXR_png" / "MCUCXR_0001_0.png").write_bytes(b"x")
    for folder in ("seg", "splits", "records"):
        (work / folder).mkdir(parents=True)
        (work / folder / "f.json").write_text(folder)
    return data, work


def test_pack_then_restore_in_a_new_session(tmp_path: Path) -> None:
    data, work = _session(tmp_path / "old")
    tbx11k = data / "tbx11k_raw" / "TBX11K"

    packed = carry.pack(data, work / "carry", "engine-x-code-v0.3", tbx11k)

    assert set(packed.archives) == {"tbx11k.tar", "nlm.tar"}
    # The saved version shows up under /kaggle/input at some depth in the new session.
    inputs = tmp_path / "input"
    (inputs / "notebooks" / "me").mkdir(parents=True)
    os.replace(work, inputs / "notebooks" / "me" / "engine-x")
    saved = carry.find_saved(inputs)
    assert saved == inputs / "notebooks" / "me" / "engine-x"

    new_data, new_work = tmp_path / "new" / "scratch", tmp_path / "new" / "working"
    restored = carry.restore(saved, new_data, new_work)

    assert restored == packed
    assert (new_data / "tbx11k_raw" / "TBX11K" / "imgs" / "tb" / "a.png").read_bytes() == b"png"
    assert (new_data / "nlm" / "MontgomerySet" / "CXR_png" / "MCUCXR_0001_0.png").exists()
    assert (new_work / "records" / "f.json").read_text() == "records"
    assert (new_work / "carry" / "manifest.json").exists()  # the next version carries it too


def test_damaged_archives_and_ambiguous_inputs_are_refused(tmp_path: Path) -> None:
    data, work = _session(tmp_path)
    carry.pack(data, work / "carry", "v", data / "tbx11k_raw")
    with (work / "carry" / "nlm.tar").open("ab") as handle:
        handle.write(b"tampered")

    with pytest.raises(ValueError, match="damaged"):
        carry.restore(work, tmp_path / "d2", tmp_path / "w2")
    assert carry.find_saved(tmp_path / "nothing") is None
    (tmp_path / "in" / "a" / "carry").mkdir(parents=True)
    (tmp_path / "in" / "b" / "carry").mkdir(parents=True)
    for name in ("a", "b"):
        (tmp_path / "in" / name / "carry" / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="more than one"):
        carry.find_saved(tmp_path / "in")
    with pytest.raises(ValueError, match="inside the scratch"):
        carry.pack(data, work / "carry", "v", tmp_path)
    with pytest.raises(FileNotFoundError):
        carry.pack(data, work / "carry", "v", data / "x", {"y.tar": "missing"})


def test_an_old_session_is_tidied_and_keeps_its_lung_model(tmp_path: Path) -> None:
    work, data = tmp_path / "working", tmp_path / "scratch"
    for folder in ("nlm", "tbx11k_raw", "seg_data", "splits", "seg"):
        (work / folder).mkdir(parents=True)
        (work / folder / "f").write_text(folder)
    (work / "nih").mkdir()
    target = tmp_path / "input.png"
    target.write_text("NIH image")
    try:
        (work / "nih" / "1.png").symlink_to(target)  # as on Kaggle (Linux CI checks this)
    except OSError:  # Windows without the symlink privilege
        (work / "nih" / "1.png").write_text("copy")

    done = carry.tidy_old_layout(work, data)

    assert "moved nlm" in done and "removed nih" in done and "removed splits" in done
    assert (data / "tbx11k_raw" / "f").read_text() == "tbx11k_raw"
    assert not (work / "nih").exists() and (work / "seg" / "f").exists()
    assert target.read_text() == "NIH image"  # a link's target is never deleted


def test_archives_with_escaping_or_special_members_are_refused(tmp_path: Path) -> None:
    for member in (tarfile.TarInfo("../outside.txt"), tarfile.TarInfo("link")):
        if member.name == "link":
            member.type, member.linkname = tarfile.SYMTYPE, "/etc/passwd"
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as archive:
            archive.addfile(member, io.BytesIO(b""))
        buffer.seek(0)
        with tarfile.open(fileobj=buffer) as archive, pytest.raises(ValueError):
            carry._check_members(archive, tmp_path)
