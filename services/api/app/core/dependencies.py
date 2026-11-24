"""Services built at start-up and stored on ``app.state``, injected into routes."""

from collections.abc import Callable

from fastapi import Request

from app.core.errors import AppError


def from_state[T](name: str, kind: type[T]) -> Callable[[Request], T]:
    """A dependency returning ``app.state.<name>``, or 503 when it was not configured
    (local development without a database or Redis)."""

    def dependency(request: Request) -> T:
        service = getattr(request.app.state, name, None)
        if not isinstance(service, kind):
            raise AppError(
                "service_unavailable", "This service is not available right now.", status_code=503
            )
        return service

    return dependency
