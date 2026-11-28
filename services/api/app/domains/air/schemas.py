"""Air-quality records: as a provider reports them, and after validation.

Particulate values are stored only in the canonical unit, micrograms per cubic metre, each with
the unit the source reported and the validator version that accepted it (Master Plan Section 8,
``aq_observations``).
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Pollutant(StrEnum):
    PM25 = "pm25"
    PM10 = "pm10"


class RejectionReason(StrEnum):
    NAIVE_TIMESTAMP = "naive_timestamp"
    FUTURE_TIMESTAMP = "future_timestamp"
    MISSING_VALUE = "missing_value"
    UNIT_NOT_CANONICAL = "unit_not_canonical"
    NEGATIVE_VALUE = "negative_value"
    IMPLAUSIBLE_VALUE = "implausible_value"


@dataclass(frozen=True, slots=True)
class DataSourceInfo:
    """Provenance and licence of a provider (Section 4.5; ``data_sources`` table)."""

    name: str
    owner: str
    source_url: str
    licence_id: str
    commercial_use_allowed: bool
    attribution_text: str | None = None
    licence_url: str | None = None


@dataclass(frozen=True, slots=True)
class Station:
    source_station_id: str
    name: str
    latitude: float
    longitude: float
    # Licence identifiers of the provider's data for this station (Section 2.3: OpenAQ licences
    # are per source and are stored per station).
    licence_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RawObservation:
    """One value exactly as the provider reported it, before any validation."""

    source_station_id: str
    observed_at: datetime
    pollutant: Pollutant
    value: float | None
    unit: str


@dataclass(frozen=True, slots=True)
class ValidatedObservation:
    source_station_id: str
    observed_at: datetime
    pollutant: Pollutant
    value_ug_m3: float
    source_unit_raw: str
    validator_version: str


@dataclass(frozen=True, slots=True)
class Rejection:
    source_station_id: str
    observed_at: datetime
    pollutant: Pollutant
    reason: RejectionReason


@dataclass(frozen=True, slots=True)
class IngestionReport:
    """Outcome of one ingestion run.

    ``stale`` lists accepted values older than the staleness limit (still valid data, but not
    usable for a personal comparison; S8, S35). ``source_suspect`` is set when the source sent a
    non-canonical unit (S27).
    """

    source: DataSourceInfo
    accepted: tuple[ValidatedObservation, ...] = ()
    rejected: tuple[Rejection, ...] = ()
    stale: tuple[ValidatedObservation, ...] = ()
    source_suspect: bool = False


@dataclass(frozen=True, slots=True)
class RawForecast:
    """One forecast value exactly as the provider reported it, before any validation.

    ``issued_at`` is when the forecast run was made or, when the provider does not say
    (Open-Meteo), when LungGuard retrieved it: the run cannot be later than that.
    """

    source_station_id: str
    issued_at: datetime
    valid_at: datetime
    pollutant: Pollutant
    value: float | None
    unit: str


@dataclass(frozen=True, slots=True)
class ValidatedForecast:
    source_station_id: str
    issued_at: datetime
    valid_at: datetime
    pollutant: Pollutant
    value_ug_m3: float
    source_unit_raw: str
    validator_version: str


@dataclass(frozen=True, slots=True)
class ForecastRejection:
    source_station_id: str
    valid_at: datetime
    pollutant: Pollutant
    reason: RejectionReason


@dataclass(frozen=True, slots=True)
class ForecastReport:
    """Outcome of one forecast ingestion run; ``source_suspect`` as for observations (S27)."""

    source: DataSourceInfo
    model: str
    accepted: tuple[ValidatedForecast, ...] = ()
    rejected: tuple[ForecastRejection, ...] = ()
    source_suspect: bool = False


@dataclass(frozen=True, slots=True)
class NearestForecast:
    """The latest forecast run at the nearest point with forecasts (Engine A input).

    ``pm25_ug_m3`` holds the hours that have a PM2.5 value; an hour without one is absent.
    """

    data_source_id: str
    source_name: str
    attribution_text: str | None
    source_suspect: bool
    station_name: str | None
    distance_km: float
    model: str
    issued_at: datetime
    pm25_ug_m3: dict[datetime, float]
