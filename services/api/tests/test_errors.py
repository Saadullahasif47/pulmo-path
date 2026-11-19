from fastapi.testclient import TestClient

from tests.conftest import SENSITIVE_MARKER

ENVELOPE_KEYS = {"code", "message", "request_id"}


def _assert_envelope(body: dict[str, object], code: str, request_id: str) -> None:
    assert ENVELOPE_KEYS <= body.keys() <= ENVELOPE_KEYS | {"details"}
    assert body["code"] == code
    assert body["request_id"] == request_id


def test_unknown_route_returns_not_found_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    _assert_envelope(response.json(), "not_found", response.headers["X-Request-ID"])


def test_wrong_method_returns_method_not_allowed_envelope(client: TestClient) -> None:
    response = client.delete("/api/v1/health")

    assert response.status_code == 405
    _assert_envelope(response.json(), "method_not_allowed", response.headers["X-Request-ID"])


def test_validation_error_names_the_field_but_never_echoes_the_value(client: TestClient) -> None:
    response = client.post("/api/v1/_test/reading", json={"pef_l_min": 9999})

    assert response.status_code == 422
    body = response.json()
    _assert_envelope(body, "validation_error", response.headers["X-Request-ID"])
    assert body["details"] == [{"field": "body.pef_l_min", "issue": "less_than_equal"}]
    assert "9999" not in response.text


def test_app_error_keeps_its_code_status_and_details(client: TestClient) -> None:
    response = client.get("/api/v1/_test/app-error")

    assert response.status_code == 403
    body = response.json()
    _assert_envelope(body, "share_revoked", response.headers["X-Request-ID"])
    assert body["details"] == [{"field": "share_id", "issue": "revoked"}]


def test_crash_returns_internal_error_without_any_internals(client: TestClient) -> None:
    response = client.get("/api/v1/_test/crash")

    assert response.status_code == 500
    _assert_envelope(response.json(), "internal_error", response.headers["X-Request-ID"])
    assert "details" not in response.json()
    for leaked in (SENSITIVE_MARKER, "RuntimeError", "Traceback", "database said"):
        assert leaked not in response.text


def test_successful_responses_are_not_wrapped(client: TestClient) -> None:
    response = client.post("/api/v1/_test/reading", json={"pef_l_min": 400})

    assert response.status_code == 200
    assert response.json() == {"pef_l_min": 400}
