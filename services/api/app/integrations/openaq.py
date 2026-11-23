"""OpenAQ API v3 adapter (development connector, Master Plan Step 0.14).

Stations are found by a fixed box around each launch city, never by a user's location. Each
station keeps the licence IDs OpenAQ reports for it (source and licence register S10: licences are
per source); whether each licence allows commercial use is checked before any commercial use.
Hourly values come from ``/v3/sensors/{id}/hours``; ``observed_at`` is the start of the hour.

The API key is sent only in the ``X-API-Key`` header and never appears in errors or logs.
"""

from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Final

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

from app.domains.air.schemas import DataSourceInfo, Pollutant, RawObservation, Station
from app.integrations.http import ProviderError, ResilientClient
from app.integrations.regions import CITY_CENTRES, city_bbox

PROVIDER: Final = "openaq"
PAGE_LIMIT: Final = 100
MAX_PAGES: Final = 20

SOURCE: Final = DataSourceInfo(
    name="OpenAQ API v3",
    owner="OpenAQ",
    source_url="https://docs.openaq.org",
    licence_id="per-source",
    licence_url="https://docs.openaq.org/resources/licenses",
    # Per-source licences; commercial use is decided per station before any commercial use.
    commercial_use_allowed=False,
    attribution_text="Air quality data from OpenAQ and its data providers",
)

_PARAMETERS: Final = {"pm25": Pollutant.PM25, "pm10": Pollutant.PM10}


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _Parameter(_Model):
    name: str
    units: str


class _Sensor(_Model):
    id: int
    parameter: _Parameter


class _Coordinates(_Model):
    latitude: float
    longitude: float


class _LicenceRef(_Model):
    id: int


class _Location(_Model):
    id: int
    name: str | None = None
    coordinates: _Coordinates | None = None
    sensors: list[_Sensor] = Field(default_factory=list)
    licenses: list[_LicenceRef] | None = None


class _LocationsPage(_Model):
    results: list[_Location]


class _Instant(_Model):
    utc: datetime


class _Period(_Model):
    datetime_from: _Instant = Field(alias="datetimeFrom")


class _Hour(_Model):
    value: float | None
    parameter: _Parameter
    period: _Period


class _HoursPage(_Model):
    results: list[_Hour]


def _utc_now() -> datetime:
    return datetime.now(UTC)


class OpenAQProvider:
    def __init__(
        self,
        client: ResilientClient,
        api_key: SecretStr,
        cities: Sequence[Station] = CITY_CENTRES,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._cities = tuple(cities)
        self._clock = clock
        self._sensors: dict[int, tuple[str, Pollutant]] = {}

    @property
    def source(self) -> DataSourceInfo:
        return SOURCE

    async def list_stations(self) -> Sequence[Station]:
        stations: dict[str, Station] = {}
        sensors: dict[int, tuple[str, Pollutant]] = {}
        for city in self._cities:
            for page in range(1, MAX_PAGES + 1):
                payload = await self._get(
                    "/v3/locations",
                    {"bbox": city_bbox(city), "limit": str(PAGE_LIMIT), "page": str(page)},
                )
                locations = _validate(_LocationsPage, payload).results
                for location in locations:
                    station_id = f"openaq-{location.id}"
                    relevant = [s for s in location.sensors if s.parameter.name in _PARAMETERS]
                    if location.coordinates is None or not relevant:
                        continue
                    stations[station_id] = Station(
                        source_station_id=station_id,
                        name=location.name or station_id,
                        latitude=location.coordinates.latitude,
                        longitude=location.coordinates.longitude,
                        licence_ids=tuple(str(lic.id) for lic in location.licenses or []),
                    )
                    for sensor in relevant:
                        sensors[sensor.id] = (station_id, _PARAMETERS[sensor.parameter.name])
                if len(locations) < PAGE_LIMIT:
                    break
        self._sensors = sensors
        return list(stations.values())

    async def fetch_observations(self, since: datetime) -> Sequence[RawObservation]:
        if not self._sensors:
            await self.list_stations()
        now = self._clock()
        observations: list[RawObservation] = []
        for sensor_id, (station_id, pollutant) in sorted(self._sensors.items()):
            for page in range(1, MAX_PAGES + 1):
                payload = await self._get(
                    f"/v3/sensors/{sensor_id}/hours",
                    {
                        "datetime_from": since.astimezone(UTC).isoformat(),
                        "datetime_to": now.astimezone(UTC).isoformat(),
                        "limit": str(PAGE_LIMIT),
                        "page": str(page),
                    },
                )
                hours = _validate(_HoursPage, payload).results
                observations.extend(
                    RawObservation(
                        source_station_id=station_id,
                        observed_at=hour.period.datetime_from.utc,
                        pollutant=pollutant,
                        value=hour.value,
                        unit=hour.parameter.units,
                    )
                    for hour in hours
                )
                if len(hours) < PAGE_LIMIT:
                    break
        return observations

    async def _get(self, path: str, params: dict[str, str]) -> object:
        return await self._client.get_json(
            path, params=params, headers={"X-API-Key": self._api_key.get_secret_value()}
        )


def _validate[ModelT: BaseModel](model: type[ModelT], payload: object) -> ModelT:
    try:
        return model.model_validate(payload)
    except ValidationError as exc:
        raise ProviderError(PROVIDER, "unexpected_response") from exc
