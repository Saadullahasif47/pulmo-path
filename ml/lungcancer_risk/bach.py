"""Bach 2003 (Bach et al., J Natl Cancer Inst 2003;95:470-478; CARET ever-smokers): 10-year
probability of a lung-cancer diagnosis, with non-lung-cancer death as a competing risk.

Ported line for line from NCI's reference implementation, ``risk.bach.10`` in the lcmodels R
package (marskar/lcmodels ``R/lcmodels.R``, GPL-2; read 2026-11-28), including its exact terms:
each spline term is ``(x - knot)^3`` switched on by ``x > floor(knot)`` (for example ``age > 53``
for the knot 53.459001), and the quit-years term ``qtyears^3`` has no switch. Each of the 10
yearly cycles adds a year of age, a year of smoking for a current smoker (``qtyears == 0``) and a
year since quitting for a former smoker.

**Not verified yet.** The reference outputs for ``test_cases/bach_reference_cases.csv`` must be
produced by running ``test_cases/bach_reference.R`` in R and committed as
``test_cases/bach_reference_outputs.csv``; until the port matches them to 4 decimal places, the
registry keeps this model locked (Section 5.8 item 2).
"""

import math
from dataclasses import dataclass
from typing import Final

YEARS: Final = 10
BASE_LUNG: Final = 0.99629
BASE_DEATH: Final = 0.9917663

# Coefficients in the order of the reference formula's model-matrix columns.
LUNG_COEFFICIENTS: Final = (
    -9.7960571,  # intercept
    -0.05827261,  # female
    0.2153936,  # asbestos
    0.070322812,  # age
    -0.00009382122,  # (age - 53.459001)^3, age > 53
    0.00018282661,  # (age - 61.954825)^3, age > 61
    -0.000089005389,  # (age - 70.910335)^3, age > 70
    -0.085684793,  # qtyears
    0.0065499693,  # qtyears^3
    -0.0068305845,  # (qtyears - 0.50513347)^3, qtyears > 0
    0.00028061519,  # (qtyears - 12.295688)^3, qtyears > 12
    0.11425297,  # smkyears
    -0.000080091477,  # (smkyears - 27.6577)^3, smkyears > 27
    0.00017069483,  # (smkyears - 40)^3, smkyears > 40
    -0.000090603358,  # (smkyears - 50.910335)^3, smkyears > 50
    0.060818386,  # cpd
    -0.00014652216,  # (cpd - 15)^3, cpd > 15
    0.00018486938,  # (cpd - 20.185718)^3, cpd > 20
    -0.000038347226,  # (cpd - 40)^3, cpd > 40
)
DEATH_COEFFICIENTS: Final = (
    -7.2036219,
    -0.49042298,
    0.06084611,
    0.099168033,
    6.2174577e-06,
    -1.2115774e-05,
    5.8983164e-06,
    -0.023358962,
    0.0019208669,
    -0.0020031611,
    8.2294194e-05,
    0.020041889,
    6.5443781e-06,
    -1.3947696e-05,
    7.4033175e-06,
    0.015490665,
    -1.737645e-05,
    2.1924149e-05,
    -4.5476985e-06,
)


@dataclass(frozen=True, slots=True)
class BachInputs:
    female: bool
    age: float
    cigarettes_per_day: float
    years_smoked: float
    years_quit: float  # 0 for a current smoker
    asbestos: bool


def _spline(x: float, knot: float, switch_above: float) -> float:
    return (x - knot) ** 3 if x > switch_above else 0.0


def _row(
    female: bool, asbestos: bool, age: float, qt: float, smk: float, cpd: float
) -> tuple[float, ...]:
    return (
        1.0,
        float(female),
        float(asbestos),
        age,
        _spline(age, 53.459001, 53),
        _spline(age, 61.954825, 61),
        _spline(age, 70.910335, 70),
        qt,
        qt**3,
        _spline(qt, 0.50513347, 0),
        _spline(qt, 12.295688, 12),
        smk,
        _spline(smk, 27.6577, 27),
        _spline(smk, 40, 40),
        _spline(smk, 50.910335, 50),
        cpd,
        _spline(cpd, 15, 15),
        _spline(cpd, 20.185718, 20),
        _spline(cpd, 40, 40),
    )


def _dot(row: tuple[float, ...], coefficients: tuple[float, ...]) -> float:
    return sum(x * b for x, b in zip(row, coefficients, strict=True))


def ten_year_risk(inputs: BachInputs) -> float:
    """``sum_i (1 - P_lung_i) * P_death_i * prod_{j<i} P_lung_j * P_death_j`` over 10 years."""
    age, smk, qt = inputs.age, inputs.years_smoked, inputs.years_quit
    free_of_cancer, alive, risk = 1.0, 1.0, 0.0
    for _ in range(YEARS):
        row = _row(inputs.female, inputs.asbestos, age, qt, smk, inputs.cigarettes_per_day)
        p_lung = BASE_LUNG ** math.exp(_dot(row, LUNG_COEFFICIENTS))
        p_death = BASE_DEATH ** math.exp(_dot(row, DEATH_COEFFICIENTS))
        risk += (1 - p_lung) * p_death * free_of_cancer * alive
        free_of_cancer *= p_lung
        alive *= p_death
        age += 1
        smk += 1 if qt == 0 else 0
        qt += 0 if qt == 0 else 1
    return risk
