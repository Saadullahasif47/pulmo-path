"""Open-Meteo Air Quality API adapter (development connector, Master Plan Step 0.14).

Open-Meteo serves CAMS model data on an ~11-45 km grid, not station measurements. The free API is
for non-commercial use only (source and licence register S11); a paid plan is needed before any
commercial use. Pakistan is outside the CAMS Europe domain, so its values come from the CAMS
global atmospheric composition forecasts (0.4 degrees, 3-hourly); attribution to CAMS and
Open-Meteo is required.

Only the fixed city points in ``regions`` are queried, never a user's location. Times are
requested as unix seconds (UTC) to avoid any time-zone ambiguity. Values are passed on exactly as
reported, with the unit Open-Meteo states, for the ingestion validator to accept or reject.
"""

import math
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, time
from typing import Final, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from app.domains.air.schemas import DataSourceInfo, Pollutant, RawForecast, RawObservation, Station
from app.integrations.http import ProviderError, ResilientClient
from app.integrations.regions import CITY_CENTRES

PROVIDER: Final = "open_meteo"
PATH: Final = "/v1/air-quality"
MAX_PAST_DAYS: Final = 92
# The planner looks ahead within today and tomorrow.
FORECAST_DAYS: Final = 2
MODEL: Final = "cams_global"

SOURCE: Final = DataSourceInfo(
    name="Open-Meteo Air Quality API (CAMS model data)",
    owner="Open-Meteo; Copernicus Atmosphere Monitoring Service (CAMS)",
    source_url="https://open-meteo.com/en/docs/air-quality-api",
    licence_id="CC-BY-4.0",
    licence_url="https://creativecommons.org/licenses/by/4.0/",
    commercial_use_allowed=False,
    attribution_text=(
        "Air quality data: CAMS global atmospheric composition forecasts (Copernicus Atmosphere "
        "Monitoring Service) via Open-Meteo.com"
    ),
)

_VARIABLES: Final = {"pm2_5": Pollutant.PM25, "pm10": Pollutant.PM10}


class _Hourly(BaseModel):
    model_config = ConfigDict(extra="ignore")

    time: list[int]
    pm2_5: list[float | None]
    pm10: list[float | None]

    @model_validator(mode="after")
    def _same_length(self) -> Self:
        if not len(self.time) == len(self.pm2_5) == len(self.pm10):
            raise ValueError("hourly arrays differ in length")
        return self


class _Response(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hourly: _Hourly
    hourly_units: dict[str, str]


def _utc_now() -> datetime:
    return datetime.now(UTC)


class OpenMeteoProvider:
    def __init__(
        self,
        client: ResilientClient,
        points: Sequence[Station] = CITY_CENTRES,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._client = client
        self._points = tuple(points)
        self._clock = clock

    @property
    def source(self) -> DataSourceInfo:
        return SOURCE

    @property
    def model(self) -> str:
        return MODEL

    async def list_stations(self) -> Sequence[Station]:
        return self._points

    async def fetch_forecast(self) -> Sequence[RawForecast]:
        """Hourly forecasts from the current UTC hour to the end of tomorrow.

        Open-Meteo does not state when the model run was made, so ``issued_at`` is the retrieval
        time: the run is at least that old, and staleness is judged from it.
        """
        now = self._clock()
        current_hour = now.replace(minute=0, second=0, microsecond=0)
        forecasts: list[RawForecast] = []
        for point in self._points:
            payload = await self._client.get_json(
                PATH,
                params={
                    "latitude": f"{point.latitude:.4f}",
                    "longitude": f"{point.longitude:.4f}",
                    "hourly": ",".join(_VARIABLES),
                    "timeformat": "unixtime",
                    "timezone": "GMT",
                    "forecast_days": str(FORECAST_DAYS),
                },
            )
            for raw in _parse(payload, point, current_hour, datetime.max.replace(tzinfo=UTC)):
                forecasts.append(
                    RawForecast(
                        source_station_id=raw.source_station_id,
                        issued_at=now,
                        valid_at=raw.observed_at,
                        pollutant=raw.pollutant,
                        value=raw.value,
                        unit=raw.unit,
                    )
                )
        return forecasts

    async def fetch_observations(self, since: datetime) -> Sequence[RawObservation]:
        now = self._clock()
        past_days = min(MAX_PAST_DAYS, max(1, math.ceil((now - since).total_seconds() / 86400)))
        observations: list[RawObservation] = []
        for point in self._points:
            payload = await self._client.get_json(
                PATH,
                params={
                    "latitude": f"{point.latitude:.4f}",
                    "longitude": f"{point.longitude:.4f}",
                    "hourly": ",".join(_VARIABLES),
                    "timeformat": "unixtime",
                    "timezone": "GMT",
                    "past_days": str(past_days),
                    "forecast_days": "1",
                },
            )
            observations.extend(_parse(payload, point, since, now))
        return observations

    async def fetch_history(self, first_day: date, last_day: date) -> Sequence[RawObservation]:
        """Hourly values for whole UTC days ``first_day`` to ``last_day`` (Step 0.15 replay).

        The same parsing and units as live ingestion; hours later than now are never returned.
        """
        if last_day < first_day:
            raise ValueError("last_day is before first_day")
        since = datetime.combine(first_day, time(), UTC)
        until = min(datetime.combine(last_day, time(23), UTC), self._clock())
        observations: list[RawObservation] = []
        for point in self._points:
            payload = await self._client.get_json(
                PATH,
                params={
                    "latitude": f"{point.latitude:.4f}",
                    "longitude": f"{point.longitude:.4f}",
                    "hourly": ",".join(_VARIABLES),
                    "timeformat": "unixtime",
                    "timezone": "GMT",
                    "start_date": first_day.isoformat(),
                    "end_date": last_day.isoformat(),
                },
            )
            observations.extend(_parse(payload, point, since, until))
        return observations


def _parse(payload: object, point: Station, since: datetime, now: datetime) -> list[RawObservation]:
    try:
        response = _Response.model_validate(payload)
    except ValidationError as exc:
        raise ProviderError(PROVIDER, "unexpected_response") from exc

    observations: list[RawObservation] = []
    for index, unix_seconds in enumerate(response.hourly.time):
        observed_at = datetime.fromtimestamp(unix_seconds, tz=UTC)
        # Observations keep only past hours; forecasts pass an open-ended window.
        if not since <= observed_at <= now:
            continue
        for variable, pollutant in _VARIABLES.items():
            values: list[float | None] = getattr(response.hourly, variable)
            observations.append(
                RawObservation(
                    source_station_id=point.source_station_id,
                    observed_at=observed_at,
                    pollutant=pollutant,
                    value=values[index],
                    unit=response.hourly_units.get(variable, ""),
                )
            )
    return observations
