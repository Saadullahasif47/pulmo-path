"""Public interface of the air domain (ADR-001): run one ingestion from a provider.

Fetch raw values, validate each one with the pure engine, and report what was accepted, rejected
and stale. ``ingest_and_store`` also stores the accepted values with their provenance in one
transaction (rejected values are never stored).
"""

from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.db import transaction
from app.domains.air import repo
from app.domains.air.engine import VALIDATOR_VERSION, is_stale, validate_observation
from app.domains.air.provider import AirQualityProvider
from app.domains.air.schemas import (
    IngestionReport,
    RawObservation,
    Rejection,
    RejectionReason,
    ValidatedObservation,
)

__all__ = ["VALIDATOR_VERSION", "AirIngestionService", "validate_all"]


def validate_all(
    raws: Sequence[RawObservation], now: datetime
) -> tuple[list[ValidatedObservation], list[Rejection]]:
    """Validate values outside a live run (the Step 0.15 replay) with the same pure engine."""
    accepted: list[ValidatedObservation] = []
    rejected: list[Rejection] = []
    for raw in raws:
        result = validate_observation(raw, now)
        if isinstance(result, Rejection):
            rejected.append(result)
        else:
            accepted.append(result)
    return accepted, rejected


class AirIngestionService:
    def __init__(self, provider: AirQualityProvider, stale_after: timedelta) -> None:
        if stale_after <= timedelta(0):
            raise ValueError("stale_after must be positive")
        self._provider = provider
        self._stale_after = stale_after

    async def ingest(self, since: datetime, now: datetime) -> IngestionReport:
        """Validate everything the provider reports since ``since``; ``now`` is the server clock."""
        if since.tzinfo is None or now.tzinfo is None:
            raise ValueError("since and now must be timezone-aware")

        accepted: list[ValidatedObservation] = []
        rejected: list[Rejection] = []
        for raw in await self._provider.fetch_observations(since):
            result = validate_observation(raw, now)
            if isinstance(result, Rejection):
                rejected.append(result)
            else:
                accepted.append(result)

        return IngestionReport(
            source=self._provider.source,
            accepted=tuple(accepted),
            rejected=tuple(rejected),
            stale=tuple(o for o in accepted if is_stale(o.observed_at, now, self._stale_after)),
            source_suspect=any(r.reason is RejectionReason.UNIT_NOT_CANONICAL for r in rejected),
        )

    async def ingest_and_store(
        self, engine: AsyncEngine, since: datetime, now: datetime
    ) -> tuple[IngestionReport, repo.StoreResult]:
        """One scheduled run: stations first (OpenAQ maps sensors there), then values."""
        stations = await self._provider.list_stations()
        report = await self.ingest(since, now)
        async with transaction(engine) as connection:
            stored = await repo.store_report(connection, report, stations)
        return report, stored
