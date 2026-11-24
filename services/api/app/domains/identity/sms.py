"""Provider-neutral SMS sending (ADR-003 item 4).

The console sender logs the code for local development only; Settings refuses it in staging and
production. "disabled" turns phone sign-in off. A real provider is added once Saad chooses one.
"""

import logging
from typing import Protocol

logger = logging.getLogger("lungguard.sms")


class SmsSender(Protocol):
    async def send_code(self, phone: str, code: str) -> None: ...


def masked(phone: str) -> str:
    return f"***{phone[-4:]}" if len(phone) > 4 else "***"


class ConsoleSmsSender:
    """Development only: writes the code to the log so the app can be used locally."""

    async def send_code(self, phone: str, code: str) -> None:
        logger.warning(
            "development sign-in code for %s: %s (console SMS sender)", masked(phone), code
        )
