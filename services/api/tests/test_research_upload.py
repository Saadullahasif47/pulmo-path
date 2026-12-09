"""Lung Check uploads: the image checks, encrypted storage, the service and the endpoint.

Every image here is generated in the test (noise and flat colour), not an X-ray or any person's
data (plan Section 2.4).
"""

import asyncio
import io
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.core.errors import AppError
from app.core.principal import Principal
from app.core.security import crypto
from app.domains.auth.dependencies import current_principal
from app.domains.research.engine import SanitizedImage, UploadRejection, sanitize, sniff
from app.domains.research.schemas import UploadReceipt
from app.domains.research.service import ResearchService
from app.integrations.research_store import EncryptedFileStore

KEY = bytes(range(32))
GPS_TAG = 0x8825
MAKE_TAG = 0x010F


def _image(fmt: str = "JPEG", size: tuple[int, int] = (400, 300), exif: bool = False) -> bytes:
    image = Image.new("RGB", size, (90, 120, 150))
    out = io.BytesIO()
    if exif:
        info = Image.Exif()
        info[MAKE_TAG] = "FixturePhone"
        info[0x0112] = 6  # orientation: rotated 90 degrees
        info[GPS_TAG] = {1: "N", 2: (31.0, 31.0, 0.0)}
        image.save(out, format=fmt, exif=info)
    else:
        image.save(out, format=fmt)
    return out.getvalue()


# --- engine ---


def test_types_are_sniffed_from_the_bytes() -> None:
    assert sniff(_image("JPEG")) == "jpeg"
    assert sniff(_image("PNG")) == "png"
    assert sniff(b"GIF89a....") is None


@pytest.mark.safety_case("S50")
def test_metadata_is_dropped_and_the_photo_is_turned_upright_in_grayscale() -> None:
    result = sanitize(_image(exif=True, size=(400, 300)), "image/jpeg")

    assert isinstance(result, SanitizedImage)
    assert (result.width, result.height) == (300, 400)  # EXIF orientation applied
    with Image.open(io.BytesIO(result.png)) as clean:
        assert clean.format == "PNG" and clean.mode == "L"
        assert not clean.getexif()
        assert "exif" not in clean.info and not clean.info.get("icc_profile")
    assert b"FixturePhone" not in result.png


def test_anything_appended_after_the_image_is_not_kept() -> None:
    payload = _image("PNG") + b"<script>hidden</script>"

    result = sanitize(payload, "image/png")

    assert isinstance(result, SanitizedImage)
    assert b"hidden" not in result.png


@pytest.mark.parametrize(
    ("data", "content_type", "kwargs", "reason"),
    [
        (_image(), "image/jpeg", {"max_bytes": 100}, UploadRejection.TOO_LARGE),
        (_image(), "image/gif", {}, UploadRejection.UNSUPPORTED_TYPE),
        (_image("PNG"), "image/jpeg", {}, UploadRejection.TYPE_MISMATCH),
        (
            b"\xff\xd8\xff" + b"not really a jpeg" * 20,
            "image/jpeg",
            {},
            UploadRejection.NOT_AN_IMAGE,
        ),
        (b"plain text", "image/png", {}, UploadRejection.NOT_AN_IMAGE),
        (_image(), "image/jpeg", {"max_pixels": 1000}, UploadRejection.TOO_MANY_PIXELS),
        (_image(size=(200, 900)), "image/jpeg", {}, UploadRejection.TOO_SMALL),
    ],
)
def test_bad_uploads_are_refused_with_a_reason(
    data: bytes, content_type: str, kwargs: dict[str, int], reason: UploadRejection
) -> None:
    assert sanitize(data, content_type, **kwargs) is reason


def test_the_declared_type_may_carry_parameters() -> None:
    assert isinstance(sanitize(_image(), "Image/JPEG; charset=binary"), SanitizedImage)


# --- storage ---


def test_images_are_stored_encrypted_and_bound_to_their_id(tmp_path: Path) -> None:
    store = EncryptedFileStore(tmp_path / "uploads", KEY)
    first, second = uuid.uuid4(), uuid.uuid4()
    png = _image("PNG")

    store.put(first, png)

    raw = (tmp_path / "uploads" / f"{first}.bin").read_bytes()
    assert png not in raw
    assert store.get(first) == png
    (tmp_path / "uploads" / f"{second}.bin").write_bytes(raw)  # copied to another ID
    with pytest.raises(crypto.DecryptionError):
        store.get(second)
    with pytest.raises(FileExistsError):
        store.put(first, png)


# --- service and endpoint ---


class Consents:
    def __init__(self, granted: bool) -> None:
        self.granted = granted

    async def has_active_grant(self, principal: Principal, consent_type: str) -> bool:
        assert consent_type == "xray_processing"
        return self.granted


PRINCIPAL = Principal(user_id=uuid.uuid4(), session_id=uuid.uuid4(), mfa_verified=False)
URL = "/api/v1/research/xray-uploads"


def _client(
    app: FastAPI, tmp_path: Path, *, enabled: bool = True, consent: bool = True, store: bool = True
) -> TestClient:
    app.state.research = ResearchService(
        enabled=enabled,
        consents=Consents(consent),
        store=EncryptedFileStore(tmp_path, KEY) if store else None,
    )
    app.dependency_overrides[current_principal] = lambda: PRINCIPAL
    return TestClient(app)


def test_an_upload_is_cleaned_stored_and_receipted(app: FastAPI, tmp_path: Path) -> None:
    client = _client(app, tmp_path)

    response = client.post(URL, content=_image(exif=True), headers={"Content-Type": "image/jpeg"})

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "received" and (body["width"], body["height"]) == (300, 400)
    stored = EncryptedFileStore(tmp_path, KEY).get(uuid.UUID(body["upload_id"]))
    assert stored.startswith(b"\x89PNG") and b"FixturePhone" not in stored


@pytest.mark.safety_case("S58")
def test_the_endpoint_does_not_exist_outside_a_research_sandbox(
    app: FastAPI, tmp_path: Path
) -> None:
    client = _client(app, tmp_path, enabled=False)

    response = client.post(URL, content=_image(), headers={"Content-Type": "image/jpeg"})

    assert (response.status_code, response.json()["code"]) == (404, "not_found")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("options", "status", "code"),
    [
        ({"consent": False}, 403, "consent_required"),
        ({"store": False}, 503, "storage_unavailable"),
    ],
)
def test_consent_and_storage_are_required(
    app: FastAPI, tmp_path: Path, options: dict[str, bool], status: int, code: str
) -> None:
    client = _client(app, tmp_path, **options)

    response = client.post(URL, content=_image(), headers={"Content-Type": "image/jpeg"})

    assert (response.status_code, response.json()["code"]) == (status, code)


def test_refusals_are_reported_with_their_reason(app: FastAPI, tmp_path: Path) -> None:
    client = _client(app, tmp_path)

    wrong_type = client.post(URL, content=_image("PNG"), headers={"Content-Type": "image/jpeg"})
    too_big = client.post(
        URL,
        content=b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024),
        headers={"Content-Type": "image/jpeg"},
    )

    assert (wrong_type.status_code, wrong_type.json()["code"]) == (422, "image_type_mismatch")
    assert (too_big.status_code, too_big.json()["code"]) == (413, "image_too_large")
    assert list(tmp_path.iterdir()) == []


def test_the_service_refuses_before_reading_when_disabled(tmp_path: Path) -> None:
    service = ResearchService(enabled=False, consents=Consents(True), store=None)

    with pytest.raises(AppError) as refused:
        asyncio.run(service.upload_xray(PRINCIPAL, "image/jpeg", _image()))
    assert refused.value.code == "not_found"


# --- "My X-rays" ---


class MemoryLog:
    """Stands in for the database log (migration 0009); keeps rows per person."""

    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, list[dict[str, object]]] = {}

    async def record(self, principal: Principal, receipt: UploadReceipt) -> None:
        self.rows.setdefault(principal.user_id, []).insert(
            0,
            {
                "upload_id": receipt.upload_id,
                "width": receipt.width,
                "height": receipt.height,
                "received_at": datetime(2026, 11, 29, 12, len(self.rows), tzinfo=UTC),
            },
        )

    async def mine(self, principal: Principal) -> list[dict[str, object]]:
        return self.rows.get(principal.user_id, [])


def test_uploads_are_listed_for_their_owner_and_wait_for_the_model(
    app: FastAPI, tmp_path: Path
) -> None:
    log = MemoryLog()
    app.state.research = ResearchService(
        enabled=True, consents=Consents(True), store=EncryptedFileStore(tmp_path, KEY), uploads=log
    )
    app.dependency_overrides[current_principal] = lambda: PRINCIPAL
    client = TestClient(app)

    receipt = client.post(URL, content=_image(), headers={"Content-Type": "image/jpeg"}).json()
    listed = client.get(URL)

    assert listed.status_code == 200
    (only,) = listed.json()
    assert only["upload_id"] == receipt["upload_id"]
    assert only["status"] == "awaiting_model" and only["result"] is None  # never made up
    other = Principal(user_id=uuid.uuid4(), session_id=uuid.uuid4(), mfa_verified=False)
    assert asyncio.run(app.state.research.my_uploads(other)) == []


def test_the_list_does_not_exist_outside_a_research_sandbox(app: FastAPI, tmp_path: Path) -> None:
    client = _client(app, tmp_path, enabled=False)
    assert client.get(URL).status_code == 404


# --- scoring with the released model ---


class FixtureScorer:
    """Stands in for the bundle: returns a fixed, labelled fixture result (not a real model)."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.seen: list[bytes] = []

    def score(self, png: bytes) -> dict[str, object]:
        self.seen.append(png)
        if self.fail:
            raise RuntimeError("fixture failure")
        return {
            "decision_state": "screen-negative-research",
            "quality_reasons": [],
            "calibrated_score": 0.12,
            "zone_probabilities": {
                "RU": 0.1,
                "RM": 0.1,
                "RL": 0.1,
                "LU": 0.1,
                "LM": 0.1,
                "LL": 0.1,
            },
            "involved_zone_count": 0,
            "model_version": "fixture-model",
        }


def _scoring_client(app: FastAPI, tmp_path: Path, scorer: FixtureScorer) -> TestClient:
    app.state.research = ResearchService(
        enabled=True,
        consents=Consents(True),
        store=EncryptedFileStore(tmp_path, KEY),
        uploads=MemoryLog(),
        scorer=scorer,
    )
    app.dependency_overrides[current_principal] = lambda: PRINCIPAL
    return TestClient(app)


def test_a_released_model_scores_the_cleaned_image_and_the_result_is_listed(
    app: FastAPI, tmp_path: Path
) -> None:
    scorer = FixtureScorer()
    client = _scoring_client(app, tmp_path, scorer)

    receipt = client.post(URL, content=_image(exif=True), headers={"Content-Type": "image/jpeg"})
    (only,) = client.get(URL).json()

    assert receipt.status_code == 201
    assert scorer.seen and scorer.seen[0].startswith(b"\x89PNG")  # the cleaned PNG, no EXIF
    assert b"FixturePhone" not in scorer.seen[0]
    assert only["status"] == "result_ready"
    assert only["result"]["decision_state"] == "screen-negative-research"
    assert only["result"]["model_version"] == "fixture-model"
    stored = next(tmp_path.glob("*.result.bin")).read_bytes()
    assert b"screen-negative" not in stored  # encrypted at rest


def test_a_scoring_failure_keeps_the_upload_waiting(app: FastAPI, tmp_path: Path) -> None:
    client = _scoring_client(app, tmp_path, FixtureScorer(fail=True))

    receipt = client.post(URL, content=_image(), headers={"Content-Type": "image/jpeg"})
    (only,) = client.get(URL).json()

    assert receipt.status_code == 201
    assert only["status"] == "awaiting_model" and only["result"] is None


def test_a_result_stored_under_an_older_key_does_not_break_the_list(
    app: FastAPI, tmp_path: Path
) -> None:
    # A development server makes a new random key at each start; earlier results then cannot
    # be decrypted. The list must still answer, with only the uploads it can read.
    log = MemoryLog()
    first = ResearchService(
        enabled=True,
        consents=Consents(True),
        store=EncryptedFileStore(tmp_path, b"\x01" * 32),
        uploads=log,
        scorer=FixtureScorer(),
    )
    app.state.research = first
    app.dependency_overrides[current_principal] = lambda: PRINCIPAL
    client = TestClient(app)
    old = client.post(URL, content=_image(), headers={"Content-Type": "image/jpeg"}).json()

    app.state.research = ResearchService(  # the "restarted" server, with another key
        enabled=True,
        consents=Consents(True),
        store=EncryptedFileStore(tmp_path, b"\x02" * 32),
        uploads=log,
        scorer=FixtureScorer(),
    )
    new = client.post(URL, content=_image(), headers={"Content-Type": "image/jpeg"}).json()
    listed = client.get(URL)

    assert listed.status_code == 200
    (only,) = listed.json()
    assert only["upload_id"] == new["upload_id"] != old["upload_id"]
    assert only["status"] == "result_ready"


def test_a_model_bundle_needs_the_tb_feature() -> None:
    from app.core.config import Settings

    with pytest.raises(ValueError, match="TB_MODEL_BUNDLE_DIR"):
        Settings(tb_model_bundle_dir="/models/bundle")


def test_a_demo_glare_limit_needs_a_model_bundle() -> None:
    from app.core.config import Settings

    with pytest.raises(ValueError, match="TB_DEMO_GLARE_MAX"):
        Settings(tb_demo_glare_max=0.08)
