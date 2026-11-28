"""Air domain storage: data sources, stations and validated observations (ADR-001 repo layer).

Every stored value keeps its provenance: each observation row references its station, and each
station its data source with licence, commercial-use and attribution fields (Master Plan
Sections 4.5 and 8). Storage is insert-only and idempotent: the runtime role has no UPDATE on
observations, so storing the same hours again changes nothing. A pollutant that arrives for an
hour already stored is not added later; providers return all pollutants for an hour together.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.air.schemas import (
    DataSourceInfo,
    ForecastReport,
    IngestionReport,
    NearestForecast,
    Pollutant,
    Station,
    ValidatedForecast,
    ValidatedObservation,
)


@dataclass(frozen=True, slots=True)
class StoreResult:
    data_source_id: str
    stations_known: int
    observations_inserted: int
    source_marked_suspect: bool


async def ensure_data_source(connection: AsyncConnection, source: DataSourceInfo) -> str:
    """Record the source once (keyed by name) and return its id."""
    inserted = (
        await connection.execute(
            text(
                "INSERT INTO data_sources (name, owner, source_url, licence_id, licence_url, "
                "commercial_use_allowed, attribution_text, accessed_at) "
                "VALUES (:name, :owner, :source_url, :licence_id, :licence_url, "
                ":commercial_use_allowed, :attribution_text, NOW()) "
                "ON CONFLICT (name) DO NOTHING RETURNING id"
            ),
            {
                "name": source.name,
                "owner": source.owner,
                "source_url": source.source_url,
                "licence_id": source.licence_id,
                "licence_url": source.licence_url,
                "commercial_use_allowed": source.commercial_use_allowed,
                "attribution_text": source.attribution_text,
            },
        )
    ).first()
    if inserted is not None:
        return str(inserted.id)
    existing = await connection.execute(
        text("SELECT id FROM data_sources WHERE name = :name"), {"name": source.name}
    )
    return str(existing.scalar_one())


async def ensure_stations(
    connection: AsyncConnection, data_source_id: str, stations: Sequence[Station]
) -> dict[str, str]:
    """Record stations once and return ``source_station_id -> station id``."""
    for station in stations:
        await connection.execute(
            text(
                "INSERT INTO aq_stations (data_source_id, source_station_id, name, location) "
                "VALUES (:source, :station, :name, "
                "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography) "
                "ON CONFLICT (data_source_id, source_station_id) DO NOTHING"
            ),
            {
                "source": data_source_id,
                "station": station.source_station_id,
                "name": station.name,
                "longitude": station.longitude,
                "latitude": station.latitude,
            },
        )
    rows = await connection.execute(
        text("SELECT id, source_station_id FROM aq_stations WHERE data_source_id = :source"),
        {"source": data_source_id},
    )
    return {row.source_station_id: str(row.id) for row in rows}


async def store_observations(
    connection: AsyncConnection,
    station_ids: dict[str, str],
    accepted: Sequence[ValidatedObservation],
) -> int:
    """Store accepted values, one row per station and hour; return how many rows were new."""
    rows: dict[tuple[str, object], dict[str, object]] = {}
    for observation in accepted:
        station_id = station_ids.get(observation.source_station_id)
        if station_id is None:
            raise ValueError("observation for a station that was not recorded")
        row = rows.setdefault(
            (station_id, observation.observed_at),
            {
                "station_id": station_id,
                "observed_at": observation.observed_at,
                "pm25": None,
                "pm10": None,
                "unit": observation.source_unit_raw,
                "validator_version": observation.validator_version,
            },
        )
        column = "pm25" if observation.pollutant is Pollutant.PM25 else "pm10"
        row[column] = observation.value_ug_m3

    inserted = 0
    for row in rows.values():
        result = await connection.execute(
            text(
                "INSERT INTO aq_observations (station_id, observed_at, pm25, pm10, "
                "source_unit_raw, validator_version) "
                "VALUES (:station_id, :observed_at, :pm25, :pm10, :unit, :validator_version) "
                "ON CONFLICT (station_id, observed_at) DO NOTHING RETURNING station_id"
            ),
            row,
        )
        inserted += 1 if result.first() is not None else 0
    return inserted


async def mark_source_suspect(connection: AsyncConnection, data_source_id: str) -> None:
    """S27: record when a source first sent a value in an unexpected unit."""
    await connection.execute(
        text(
            "UPDATE data_sources SET suspect_since = COALESCE(suspect_since, NOW()) WHERE id = :id"
        ),
        {"id": data_source_id},
    )


async def store_report(
    connection: AsyncConnection, report: IngestionReport, stations: Sequence[Station]
) -> StoreResult:
    """Store one ingestion run with its provenance. Rejected values are never stored."""
    data_source_id = await ensure_data_source(connection, report.source)
    station_ids = await ensure_stations(connection, data_source_id, stations)
    inserted = await store_observations(connection, station_ids, report.accepted)
    if report.source_suspect:
        await mark_source_suspect(connection, data_source_id)
    return StoreResult(
        data_source_id=data_source_id,
        stations_known=len(station_ids),
        observations_inserted=inserted,
        source_marked_suspect=report.source_suspect,
    )


async def store_forecasts(
    connection: AsyncConnection,
    station_ids: dict[str, str],
    model: str,
    accepted: Sequence[ValidatedForecast],
) -> int:
    """Store accepted forecast values, one row per station, run and hour; return new rows."""
    rows: dict[tuple[str, object, object], dict[str, object]] = {}
    for forecast in accepted:
        station_id = station_ids.get(forecast.source_station_id)
        if station_id is None:
            raise ValueError("forecast for a station that was not recorded")
        row = rows.setdefault(
            (station_id, forecast.issued_at, forecast.valid_at),
            {
                "station_id": station_id,
                "issued_at": forecast.issued_at,
                "valid_at": forecast.valid_at,
                "pm25": None,
                "pm10": None,
                "model": model,
            },
        )
        row["pm25" if forecast.pollutant is Pollutant.PM25 else "pm10"] = forecast.value_ug_m3

    inserted = 0
    for row in rows.values():
        result = await connection.execute(
            text(
                "INSERT INTO aq_forecasts (station_id, issued_at, valid_at, pm25, pm10, model) "
                "VALUES (:station_id, :issued_at, :valid_at, :pm25, :pm10, :model) "
                "ON CONFLICT (station_id, issued_at, valid_at) DO NOTHING RETURNING station_id"
            ),
            row,
        )
        inserted += 1 if result.first() is not None else 0
    return inserted


async def store_forecast_report(
    connection: AsyncConnection, report: ForecastReport, stations: Sequence[Station]
) -> StoreResult:
    """Store one forecast run with its provenance. Rejected values are never stored."""
    data_source_id = await ensure_data_source(connection, report.source)
    station_ids = await ensure_stations(connection, data_source_id, stations)
    inserted = await store_forecasts(connection, station_ids, report.model, report.accepted)
    if report.source_suspect:
        await mark_source_suspect(connection, data_source_id)
    return StoreResult(
        data_source_id=data_source_id,
        stations_known=len(station_ids),
        observations_inserted=inserted,
        source_marked_suspect=report.source_suspect,
    )


async def latest_forecast_near(
    connection: AsyncConnection, latitude: float, longitude: float, max_km: float
) -> NearestForecast | None:
    """The latest run at the nearest point within ``max_km`` that has any forecast, or None."""
    nearest = (
        await connection.execute(
            text(
                "SELECT s.id, s.name AS station_name, s.data_source_id, d.name AS source_name, "
                "d.attribution_text, d.suspect_since IS NOT NULL AS suspect, "
                "ST_Distance(s.location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) "
                "AS distance_m "
                "FROM aq_stations s JOIN data_sources d ON d.id = s.data_source_id "
                "WHERE ST_DWithin(s.location, "
                "ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :max_m) "
                "AND EXISTS (SELECT 1 FROM aq_forecasts f WHERE f.station_id = s.id) "
                "ORDER BY distance_m, s.id LIMIT 1"
            ),
            {"lat": latitude, "lon": longitude, "max_m": max_km * 1000},
        )
    ).first()
    if nearest is None:
        return None
    rows = (
        await connection.execute(
            text(
                "SELECT issued_at, valid_at, pm25, model FROM aq_forecasts "
                "WHERE station_id = :station AND issued_at = "
                "(SELECT max(issued_at) FROM aq_forecasts WHERE station_id = :station) "
                "ORDER BY valid_at"
            ),
            {"station": nearest.id},
        )
    ).all()
    return NearestForecast(
        data_source_id=str(nearest.data_source_id),
        source_name=nearest.source_name,
        attribution_text=nearest.attribution_text,
        source_suspect=bool(nearest.suspect),
        station_name=nearest.station_name,
        distance_km=float(nearest.distance_m) / 1000,
        model=rows[0].model,
        issued_at=rows[0].issued_at,
        pm25_ug_m3={row.valid_at: float(row.pm25) for row in rows if row.pm25 is not None},
    )
