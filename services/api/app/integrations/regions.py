"""Fixed query regions for air-quality providers: the plan's launch cities (Master Plan Section 1).

Providers are queried only at these fixed points and boxes, never with a user's location
(privacy data map DF-07, control P2). Coordinates are approximate city centres in WGS84 and are
used only to choose which model grid cells or stations to read.
"""

from typing import Final

from app.domains.air.schemas import Station

CITY_CENTRES: Final = (
    Station("city-lahore", "Lahore", 31.5204, 74.3587),
    Station("city-faisalabad", "Faisalabad", 31.4504, 73.1350),
    Station("city-multan", "Multan", 30.1575, 71.5249),
    Station("city-bahawalpur", "Bahawalpur", 29.3956, 71.6836),
)

# Half-width of each city's search box in degrees (about 25 km).
CITY_BOX_HALF_WIDTH_DEG: Final = 0.25


def city_bbox(centre: Station, half_width: float = CITY_BOX_HALF_WIDTH_DEG) -> str:
    """``minLon,minLat,maxLon,maxLat`` with four decimals, as OpenAQ's ``bbox`` expects."""
    return ",".join(
        f"{value:.4f}"
        for value in (
            centre.longitude - half_width,
            centre.latitude - half_width,
            centre.longitude + half_width,
            centre.latitude + half_width,
        )
    )
