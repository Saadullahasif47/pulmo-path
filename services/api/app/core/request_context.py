"""Per-request context shared by middleware, error handlers and logging."""

import uuid
from contextvars import ContextVar, Token

REQUEST_ID_HEADER = "X-Request-ID"

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


def new_request_id() -> str:
    return str(uuid.uuid4())


def accept_or_new(candidate: str | None) -> str:
    """Reuse a caller's request ID only if it is a well-formed UUID.

    Anything else is replaced with a new ID, so arbitrary client text never reaches logs or
    response headers.
    """
    if candidate is not None:
        try:
            return str(uuid.UUID(candidate))
        except ValueError:
            return new_request_id()
    return new_request_id()


def get_request_id() -> str | None:
    return _request_id.get()


def set_request_id(request_id: str) -> Token[str | None]:
    return _request_id.set(request_id)


def reset_request_id(token: Token[str | None]) -> None:
    _request_id.reset(token)
