"""The interface every air-quality provider implements (mock now; OpenAQ, Open-Meteo, Punjab EPA).

It deliberately takes no user location: providers are queried by station or region only, so a
user's coordinates can never leave the server (privacy data map DF-07, control P2).
Real HTTP adapters add timeouts, bounded retries with jitter and a circuit-open state
(Master Plan Section 15.4) behind this same interface.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol, runtime_checkable

from app.domains.air.schemas import DataSourceInfo, RawForecast, RawObservation, Station


@runtime_checkable
class AirQualityProvider(Protocol):
    @property
    def source(self) -> DataSourceInfo:
        """Provenance and licence of every value this provider returns."""
        ...

    async def list_stations(self) -> Sequence[Station]:
        """Stations this provider covers in the configured region."""
        ...

    async def fetch_observations(self, since: datetime) -> Sequence[RawObservation]:
        """Raw observations made at or after ``since`` (timezone-aware), exactly as reported."""
        ...


@runtime_checkable
class ForecastProvider(Protocol):
    """A provider of hourly forecasts at fixed points (Open-Meteo now), for the planner."""

    @property
    def source(self) -> DataSourceInfo: ...

    @property
    def model(self) -> str:
        """The forecast model, stored with every value (``aq_forecasts.model``)."""
        ...

    async def list_stations(self) -> Sequence[Station]: ...

    async def fetch_forecast(self) -> Sequence[RawForecast]:
        """Hourly values from the current hour onwards, from the latest run."""
        ...
