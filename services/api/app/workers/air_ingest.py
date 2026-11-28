"""One air-quality ingestion run: ``python -m app.workers.air_ingest --provider open-meteo``.

Plan Section 10.3 item 4: the mock adapter plus real providers, stored with provenance,
freshness and licence fields. Run it on a schedule (for example hourly). Providers are queried
only at the fixed city points, never with a user's location (DF-07, P2). Prints a JSON summary;
exit status 1 means the provider could not be reached, so nothing was stored.

``--forecast`` (Open-Meteo only) stores the latest hourly forecast for today and tomorrow instead,
the Smog Planner's input: ``python -m app.workers.air_ingest --provider open-meteo --forecast``.
"""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings
from app.domains.air.provider import AirQualityProvider
from app.domains.air.service import AirIngestionService, ForecastIngestionService
from app.integrations.http import ProviderError, ResilientClient, build_http_client
from app.integrations.mock_air import MockAirQualityProvider, MockScenario
from app.integrations.open_meteo import OpenMeteoProvider
from app.integrations.openaq import OpenAQProvider

PROVIDERS = ("mock", "open-meteo", "openaq")


def _parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one air-quality ingestion.")
    parser.add_argument("--provider", choices=PROVIDERS, required=True)
    parser.add_argument("--hours", type=int, default=3, help="look-back window (1-72 hours)")
    parser.add_argument(
        "--scenario", choices=[s.value for s in MockScenario], default=MockScenario.NORMAL.value
    )
    parser.add_argument(
        "--forecast", action="store_true", help="store the hourly forecast (open-meteo only)"
    )
    return parser.parse_args(argv)


async def run_forecast(settings: Settings) -> int:
    if settings.database_url is None:
        sys.stderr.write("DATABASE_URL is not set\n")
        return 1
    http = build_http_client(settings.open_meteo_base_url)
    service = ForecastIngestionService(OpenMeteoProvider(ResilientClient("open-meteo", http)))
    engine = create_async_engine(settings.database_url.get_secret_value(), poolclass=NullPool)
    try:
        report, stored = await service.ingest_and_store(engine, datetime.now(UTC))
    except ProviderError as error:
        sys.stderr.write(f"provider unavailable: {error.provider} ({error.reason})\n")
        return 1
    finally:
        await engine.dispose()
        await http.aclose()
    summary = {
        "source": report.source.name,
        "model": report.model,
        "accepted": len(report.accepted),
        "rejected": len(report.rejected),
        "stored": stored.observations_inserted,
        "stations": stored.stations_known,
        "source_marked_suspect": stored.source_marked_suspect,
    }
    sys.stdout.write(json.dumps(summary) + "\n")
    return 0


async def run(settings: Settings, provider_name: str, hours: int, scenario: str = "normal") -> int:
    if settings.database_url is None:
        sys.stderr.write("DATABASE_URL is not set\n")
        return 1
    if not 1 <= hours <= 72:
        sys.stderr.write("--hours must be between 1 and 72\n")
        return 1
    http = None
    provider: AirQualityProvider
    if provider_name == "mock":
        provider = MockAirQualityProvider(MockScenario(scenario))
    elif provider_name == "open-meteo":
        http = build_http_client(settings.open_meteo_base_url)
        provider = OpenMeteoProvider(ResilientClient("open-meteo", http))
    else:
        if settings.openaq_api_key is None:
            sys.stderr.write("OPENAQ_API_KEY is not set\n")
            return 1
        http = build_http_client(settings.openaq_base_url)
        provider = OpenAQProvider(ResilientClient("openaq", http), settings.openaq_api_key)

    engine = create_async_engine(settings.database_url.get_secret_value(), poolclass=NullPool)
    service = AirIngestionService(provider, timedelta(minutes=settings.aq_stale_after_min))
    now = datetime.now(UTC)
    try:
        report, stored = await service.ingest_and_store(engine, now - timedelta(hours=hours), now)
    except ProviderError as error:
        sys.stderr.write(f"provider unavailable: {error.provider} ({error.reason})\n")
        return 1
    finally:
        await engine.dispose()
        if http is not None:
            await http.aclose()
    summary = {
        "source": report.source.name,
        "accepted": len(report.accepted),
        "rejected": len(report.rejected),
        "stale": len(report.stale),
        "stored": stored.observations_inserted,
        "stations": stored.stations_known,
        "source_marked_suspect": stored.source_marked_suspect,
    }
    sys.stdout.write(json.dumps(summary) + "\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse(argv)
    if args.forecast:
        if args.provider != "open-meteo":
            sys.stderr.write("--forecast needs --provider open-meteo\n")
            return 1
        return asyncio.run(run_forecast(get_settings()))
    return asyncio.run(run(get_settings(), str(args.provider), int(args.hours), str(args.scenario)))


if __name__ == "__main__":
    raise SystemExit(main())
