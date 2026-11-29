"""Public interface of the exposure domain: the Smog Planner comparison (Section 5.1, Stage 3).

Finds the latest forecast near the person's rounded location, builds the options with the pure
engine and returns them with certainty and provenance. Nothing is stored: the location is used
for this one calculation only, after rounding to about 100 m (privacy data map DF-06).
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Final, Protocol

from app.domains.air.schemas import NearestForecast, Pollutant
from app.domains.exposure.engine import METHOD_VERSION, PLANNER_VERSION, compare_options
from app.domains.exposure.guidance import GUIDANCE_VERSION, SOURCES, guidance_for
from app.domains.exposure.schemas import (
    AirSourceOut,
    Certainty,
    CertaintyReason,
    ComparedOption,
    ExposureIndex,
    GuidanceOut,
    HourlySeries,
    Limitation,
    NoIndex,
    NoRelative,
    OptionOut,
    OutdoorOption,
    PlanComparison,
    PlanRequest,
    Relative,
    SourceKind,
)

# Three decimals of a degree is about 110 m of latitude (Section 11 item 15).
COORDINATE_DECIMALS: Final = 3

# Every comparison states what the number is not (Section 5.1 item 4, Claims Policy).
LIMITATIONS: Final = (Limitation.RELATIVE_NOT_A_DOSE, Limitation.NOT_A_PERSONAL_MEASUREMENT)


class ForecastLookup(Protocol):
    async def latest_near(
        self, latitude: float, longitude: float, max_km: float
    ) -> NearestForecast | None: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _option_out(compared: ComparedOption) -> OptionOut:
    option, index, relative = compared.option, compared.index, compared.relative
    outdoor = option if isinstance(option, OutdoorOption) else None
    return OptionOut(
        kind=compared.kind,
        start=outdoor.start if outdoor else None,
        duration_min=round(outdoor.duration / timedelta(minutes=1)) if outdoor else None,
        activity=outdoor.activity if outdoor else None,
        exposure_index=index.value if isinstance(index, ExposureIndex) else None,
        no_index_reason=index.reason if isinstance(index, NoIndex) else None,
        relative_to_planned=relative.value if isinstance(relative, Relative) else None,
        no_relative_reason=relative.reason if isinstance(relative, NoRelative) else None,
    )


def _source_out(nearest: NearestForecast) -> AirSourceOut:
    return AirSourceOut(
        name=nearest.source_name,
        attribution=nearest.attribution_text,
        point_name=nearest.station_name,
        distance_km=round(nearest.distance_km, 1),
        model=nearest.model,
        kind=SourceKind.FORECAST,
    )


def _hours_overlapping(option: OutdoorOption) -> list[datetime]:
    first = option.start.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    hours, hour = [], first
    while hour < option.end:
        hours.append(hour)
        hour += timedelta(hours=1)
    return hours


def _guidance(series: HourlySeries, planned: OutdoorOption) -> GuidanceOut | None:
    """Published guidance from the forecast hours the planned activity overlaps; none if any
    hour is missing (the comparison abstains then too)."""
    hours = _hours_overlapping(planned)
    if any(hour not in series.values_ug_m3 for hour in hours):
        return None
    found = guidance_for([series.values_ug_m3[hour] for hour in hours])
    return GuidanceOut(
        aqi_category=found.category.value,
        pm25_ug_m3=found.pm25_ug_m3,
        basis="highest_hourly_forecast_during_activity",
        sensitive_groups=[a.value for a in found.sensitive_groups],
        everyone_else=[a.value for a in found.everyone_else],
        tips=[t.value for t in found.tips],
        guidance_version=GUIDANCE_VERSION,
        sources=list(SOURCES),
    )


def _unavailable(reason: CertaintyReason, nearest: NearestForecast | None) -> PlanComparison:
    return PlanComparison(
        certainty=Certainty.ABSTAIN,
        certainty_reasons=[reason],
        data_as_of=nearest.issued_at if nearest else None,
        source=_source_out(nearest) if nearest else None,
        options=[],
        limitations=list(LIMITATIONS),
        method_version=METHOD_VERSION,
        planner_version=PLANNER_VERSION,
    )


class PlannerService:
    def __init__(
        self,
        forecasts: ForecastLookup,
        stale_after: timedelta,
        max_station_km: float,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if stale_after <= timedelta(0) or max_station_km <= 0:
            raise ValueError("stale_after and max_station_km must be positive")
        self._forecasts = forecasts
        self._stale_after = stale_after
        self._max_km = max_station_km
        self._clock = clock

    async def compare(self, request: PlanRequest) -> PlanComparison:
        latitude = round(request.latitude, COORDINATE_DECIMALS)
        longitude = round(request.longitude, COORDINATE_DECIMALS)
        nearest = await self._forecasts.latest_near(latitude, longitude, self._max_km)
        if nearest is None:
            return _unavailable(CertaintyReason.NO_DATA_NEARBY, None)
        if nearest.source_suspect:  # S27: a source that changed units is not used
            return _unavailable(CertaintyReason.SOURCE_SUSPECT, nearest)
        series = HourlySeries(
            Pollutant.PM25, nearest.data_source_id, SourceKind.FORECAST, nearest.pm25_ug_m3
        )
        planned = OutdoorOption(
            request.start, timedelta(minutes=request.duration_min), request.activity
        )
        comparison = compare_options(
            planned,
            series,
            now=self._clock(),
            data_as_of=nearest.issued_at,
            stale_after=self._stale_after,
        )
        return PlanComparison(
            certainty=comparison.certainty,
            certainty_reasons=list(comparison.reasons),
            data_as_of=comparison.data_as_of,
            source=_source_out(nearest),
            options=[_option_out(option) for option in comparison.options],
            limitations=list(LIMITATIONS),
            method_version=comparison.method_version,
            planner_version=comparison.planner_version,
            guidance=None
            if comparison.certainty is Certainty.ABSTAIN
            else _guidance(series, planned),
        )
