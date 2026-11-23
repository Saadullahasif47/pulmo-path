"""Structured JSON logging with an allowlist of fields (Master Plan Section 15.4, Observability).

Only the fields in ``ALLOWED_FIELDS`` are ever written, so health data, tokens, phone numbers and
precise coordinates cannot reach the logs through ``extra=``. Exception messages are not logged
either, because they can carry input values; only the exception type and stack frames are.

Third-party loggers that write full URLs (with query strings that may hold API keys or
coordinates) are raised to WARNING.
"""

import json
import logging
import sys
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Final

from app.core.request_context import get_request_id

ALLOWED_FIELDS: Final[frozenset[str]] = frozenset(
    {
        "request_id",
        "release_version",
        "git_sha",
        "mobile_build",
        "update_id",
        "endpoint",
        "method",
        "status_code",
        "duration_ms",
        "upstream_provider",
        "upstream_latency_ms",
        "recommendation_id",
        "rule_table_version",
        "model_version",
        "certainty_state",
        "aq_source",
        "aq_age_seconds",
        "worker_job_id",
        "readiness_check",
    }
)

# Libraries whose INFO lines contain full request URLs, including query strings.
QUIETED_LOGGERS: Final[tuple[str, ...]] = ("httpx", "httpcore", "uvicorn.access")

_HANDLER_NAME: Final = "lungguard-json"
_state: dict[str, bool] = {"record_factory_installed": False}


class JsonFormatter(logging.Formatter):
    """Formats a record as one JSON object, keeping only allowlisted extra fields."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for field in ALLOWED_FIELDS:
            if field in record.__dict__:
                entry[field] = record.__dict__[field]
        if record.exc_info is not None and record.exc_info[0] is not None:
            exc_type, _, exc_tb = record.exc_info
            entry["exception_type"] = exc_type.__name__
            entry["stack"] = [
                f"{frame.filename}:{frame.lineno} in {frame.name}"
                for frame in traceback.extract_tb(exc_tb)
            ]
        return json.dumps(entry, default=str)


def _install_request_id_record_factory() -> None:
    """Stamp the current request ID onto each record when it is created.

    Stamping at creation (not at formatting) keeps the ID correct even when a record is
    formatted later, for example by a queued or test handler. Callers must not pass
    ``request_id`` in ``extra=``; logging would reject it as an overwrite.
    """
    if _state["record_factory_installed"]:
        return
    previous: Callable[..., logging.LogRecord] = logging.getLogRecordFactory()

    def factory(*args: object, **kwargs: object) -> logging.LogRecord:
        record = previous(*args, **kwargs)
        request_id = get_request_id()
        if request_id is not None:
            # Stored like any ``extra=`` field; LogRecord declares no such attribute.
            record.__dict__["request_id"] = request_id
        return record

    logging.setLogRecordFactory(factory)
    _state["record_factory_installed"] = True


def configure_logging(level: str = "INFO") -> None:
    """Install the JSON handler and request-ID stamping once (safe to call repeatedly)."""
    _install_request_id_record_factory()
    for name in QUIETED_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    root = logging.getLogger()
    root.setLevel(level)
    if any(handler.get_name() == _HANDLER_NAME for handler in root.handlers):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
