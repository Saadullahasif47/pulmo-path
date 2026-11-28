"""Does the ranking of planner options survive the activity-weight uncertainty? (spec Section 8).

Paper 2 groundwork, pre-specified on 2026-11-28 before any result was seen. For each scenario
the options with a number are ordered by exposure index (ties by display order). The ranking is
recomputed with the weights at every corner of the published ranges (spec Section 4: the
adult-group means, and the 95th percentiles); a scenario is *stable* when the lowest-index
option, or the whole order, is the same under the method's weights and every corner. Pure
functions, no I/O.

Only the activity-weight part of Section 8 is covered here: station distance, forecast error and
indoor/outdoor assumptions need ground and forecast data that the replay set does not have yet.
"""

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from app.domains.exposure.engine import ACTIVITY_WEIGHTS, alternatives, exposure_index
from app.domains.exposure.schemas import Activity, ExposureIndex, HourlySeries, OutdoorOption

# Spec Section 4 ("Range across adult groups (means)" and "Range using 95th percentiles"). Rest is
# the reference (1.0) in every set.
WEIGHT_RANGES: Final[Mapping[str, Mapping[Activity, tuple[float, float]]]] = MappingProxyType(
    {
        "adult_group_means": MappingProxyType(
            {
                Activity.LIGHT: (2.40, 2.86),
                Activity.MODERATE: (5.00, 6.28),
                Activity.VIGOROUS: (9.40, 11.90),
            }
        ),
        "percentile_95": MappingProxyType(
            {
                Activity.LIGHT: (2.08, 2.46),
                Activity.MODERATE: (4.43, 5.85),
                Activity.VIGOROUS: (9.03, 11.69),
            }
        ),
    }
)


def corner_weights(ranges: Mapping[Activity, tuple[float, float]]) -> list[dict[Activity, float]]:
    """Every combination of each activity's low and high weight (8 sets for 3 activities)."""
    activities = sorted(ranges, key=list(Activity).index)
    corners = []
    for choice in itertools.product((0, 1), repeat=len(activities)):
        weights = {Activity.REST: 1.0}
        weights.update({a: ranges[a][c] for a, c in zip(activities, choice, strict=True)})
        corners.append(weights)
    return corners


def ranking(
    planned: OutdoorOption, series: HourlySeries, weights: Mapping[Activity, float]
) -> tuple[int, ...]:
    """Positions (in display order) of the options with a number, lowest index first."""
    scored = []
    for position, (_, option) in enumerate(alternatives(planned, series)):
        found = exposure_index(option, series, weights)
        if isinstance(found, ExposureIndex):
            scored.append((found.value, position))
    return tuple(position for _, position in sorted(scored))


@dataclass(frozen=True, slots=True)
class Stability:
    options: int  # options with a number under the method's weights
    top_kind: str | None  # later / shorter / lighter / planned: lowest index, method's weights
    top_stable: dict[str, bool]  # per range set: the lowest-index option never changes
    ranking_stable: dict[str, bool]  # per range set: the whole order never changes


def stability(planned: OutdoorOption, series: HourlySeries) -> Stability:
    base = ranking(planned, series, ACTIVITY_WEIGHTS)
    kinds = [kind.value for kind, _ in alternatives(planned, series)]
    top: dict[str, bool] = {}
    order: dict[str, bool] = {}
    for name, ranges in WEIGHT_RANGES.items():
        rankings = [ranking(planned, series, w) for w in corner_weights(ranges)]
        top[name] = bool(base) and all(r[:1] == base[:1] for r in rankings)
        order[name] = bool(base) and all(r == base for r in rankings)
    return Stability(len(base), kinds[base[0]] if base else None, top, order)


def share(values: Sequence[bool]) -> float | None:
    return sum(values) / len(values) if values else None
