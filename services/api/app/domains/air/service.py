"""Public interface of the air domain (ADR-001): run one ingestion from a provider.

Fetch raw values, validate each one with the pure engine, and report what was accepted, rejected
and stale. Storing accepted values arrives with the migrations (Step 0.19).
"""

from datetime import datetime, timedelta

from app.domains.air.engine import is_stale, validate_observation
from app.domains.air.provider import AirQualityProvider
from app.domains.air.schemas import (
    IngestionReport,
    Rejection,
    RejectionReason,
    ValidatedObservation,
)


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
