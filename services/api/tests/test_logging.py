import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.core.logging import ALLOWED_FIELDS, JsonFormatter, configure_logging
from tests.conftest import SENSITIVE_MARKER

BASE_KEYS = {"timestamp", "level", "logger", "event"}
EXCEPTION_KEYS = {"exception_type", "stack"}


def _json_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, object]]:
    formatter = JsonFormatter()
    return [json.loads(formatter.format(record)) for record in caplog.records]


def test_access_log_has_only_allowed_fields(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="lungguard.access"):
        response = client.get("/api/v1/health?token=secret-value")

    (line,) = [entry for entry in _json_lines(caplog) if entry["event"] == "request"]
    assert set(line) <= BASE_KEYS | ALLOWED_FIELDS
    assert line["endpoint"] == "/api/v1/health"
    assert line["status_code"] == 200
    assert line["request_id"] == response.headers["X-Request-ID"]
    assert line["release_version"] == "9.9.9-test"
    assert "secret-value" not in json.dumps(line)


def test_unhandled_exception_log_omits_the_exception_message(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        client.get("/api/v1/_test/crash")

    lines = _json_lines(caplog)
    (crash,) = [entry for entry in lines if entry["event"] == "unhandled_exception"]
    assert crash["exception_type"] == "RuntimeError"
    assert crash["stack"]
    assert set(crash) <= BASE_KEYS | ALLOWED_FIELDS | EXCEPTION_KEYS
    assert SENSITIVE_MARKER not in json.dumps(lines)
    (access,) = [entry for entry in lines if entry["event"] == "request"]
    assert access["status_code"] == 500


def test_extra_fields_outside_the_allowlist_are_dropped() -> None:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "event", None, None)
    record.__dict__.update({"phone_number": "+923001234567", "status_code": 200})

    entry = json.loads(JsonFormatter().format(record))

    assert "phone_number" not in entry
    assert entry["status_code"] == 200


def test_third_party_url_logging_is_suppressed(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        client.get("/api/v1/health?api_key=secret-value")

    assert not [r for r in caplog.records if r.name.startswith(("httpx", "httpcore", "uvicorn"))]
    assert "secret-value" not in json.dumps(_json_lines(caplog))


def test_request_id_is_kept_when_a_record_is_formatted_later(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="lungguard.access"):
        response = client.get("/api/v1/health")

    # Formatting happens here, after the request finished and its context was reset.
    (line,) = [entry for entry in _json_lines(caplog) if entry["event"] == "request"]
    assert line["request_id"] == response.headers["X-Request-ID"]


def test_records_outside_a_request_have_no_request_id() -> None:
    record = logging.getLogger("t").makeRecord("t", logging.INFO, __file__, 1, "event", None, None)

    assert "request_id" not in json.loads(JsonFormatter().format(record))


def test_configure_logging_installs_one_handler_only() -> None:
    root = logging.getLogger()
    before = len(root.handlers)

    configure_logging()
    configure_logging()

    assert len(root.handlers) <= before + 1
    assert sum(1 for h in root.handlers if h.get_name() == "lungguard-json") == 1
