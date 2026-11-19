import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.request_context import accept_or_new


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


def test_each_response_carries_a_new_request_id(client: TestClient) -> None:
    first = client.get("/api/v1/health").headers["X-Request-ID"]
    second = client.get("/api/v1/health").headers["X-Request-ID"]

    assert _is_uuid(first)
    assert _is_uuid(second)
    assert first != second


def test_a_valid_caller_request_id_is_reused(client: TestClient) -> None:
    caller_id = str(uuid.uuid4())

    response = client.get("/api/v1/health", headers={"X-Request-ID": caller_id})

    assert response.headers["X-Request-ID"] == caller_id


@pytest.mark.parametrize("bad", ["abc", "x" * 500, "1; DROP TABLE users", "evil\\nINFO fake"])
def test_an_invalid_caller_request_id_is_replaced(client: TestClient, bad: str) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": bad})

    returned = response.headers["X-Request-ID"]
    assert returned != bad
    assert _is_uuid(returned)


def test_accept_or_new_normalises_uuid_format() -> None:
    raw = uuid.uuid4()

    assert accept_or_new(str(raw).upper()) == str(raw)
    assert _is_uuid(accept_or_new(None))
