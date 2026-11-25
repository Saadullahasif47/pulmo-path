"""AAMOS-00 feasibility check for Paper 2 (Step 0.16; DEC-16 and DEC-17 as revised 2026-11-25).

The supervisor removed Engine C from the FYP on 2026-11-25. This check stays as a Paper 2
finding: whether AAMOS-00 could support an attack-risk model at all.

``python -m risk.aamos_audit --data ml/data/aamos00 --out ml/risk``

Reads the public AAMOS-00 files (CC BY 4.0, source register S9; smartwatch files not needed,
plan 5.3 item 2) and reports, as aggregates only:

- participants, follow-up and how many days each data source covers;
- the primary outcome as far as the data allow. DEC-16 asks for systemic steroids for at least
  3 days, or an emergency visit or admission needing them. AAMOS-00 records weekly whether
  systemic steroids were used more than usual and whether an emergency visit or admission
  happened (and how many days ago), but not course length or what an emergency visit needed.
  So only a self-reported proxy is counted, never called clinician-confirmed. Events at least
  7 days apart count as separate episodes (DEC-16);
- event counts by definition (DEC-17): severe (the proxy above); moderate (ATS/ERS 2009: worse
  symptoms, lung function and reliever use for at least 2 days) is **not counted**, because
  AAMOS-00's daily items record usual symptoms (yes/no) and reliever puffs, not change from the
  participant's baseline, and how much change counts is the pulmonologist's call; a peak-flow
  proxy (peak flow below 80% of the participant's own stated best on at least 2 consecutive
  days, the yellow zone of the NAEPP EPR-3 2007 action plan) is counted and labelled as a proxy;
- per-participant event counts and how many days each data source covers (missingness);
- the sample size an 8-predictor logistic model would need by the Riley et al. criteria (BMJ
  2020; the ``pmsampsize`` method), against what AAMOS-00 has. The unit is a participant-day
  with a daily questionnaire; the outcome is a severe-proxy episode starting within the next
  7 days (DEC-16's primary horizon). The anticipated Cox-Snell R-squared is 15% of its maximum,
  Riley's conservative default when no earlier model exists. Days of one participant are not
  independent, so the true requirement is larger still. "Model development is not supported"
  is an acceptable, reportable conclusion.

Dates in AAMOS-00 are days after each participant started phase 2.
"""

import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

EPISODE_GAP_DAYS: Final = 7  # DEC-16: events at least 7 days apart are separate
# Weekly reports are 7 days apart, so one course spanning two weeks would count twice under the
# 7-day rule; the conservative count merges reports in consecutive weeks.
CONSERVATIVE_GAP_DAYS: Final = 14
CANDIDATE_FEATURES: Final = (  # plan 5.3 item 2
    "symptoms",
    "reliever use",
    "peak flow vs personal best",
    "exposure index 1 day",
    "exposure index 3 days",
    "exposure index 7 days",
    "temperature",
    "humidity",
)
ORAL_MORE_THAN_USUAL: Final = 3
HORIZON_DAYS: Final = 7  # DEC-16 primary horizon
PEF_PROXY_SHARE: Final = 0.80  # NAEPP EPR-3 (2007) yellow zone: below 80% of personal best
PEF_PROXY_DAYS: Final = 2  # consecutive days (ATS/ERS 2009 moderate exacerbation duration)
TARGET_SHRINKAGE: Final = 0.9  # Riley et al. 2020, criterion 1
OPTIMISM_DELTA: Final = 0.05  # criterion 2: R-squared optimism at most 0.05
INTERCEPT_MARGIN: Final = 0.05  # criterion 3: outcome proportion within +-0.05
R2_SHARE_OF_MAX: Final = 0.15  # anticipated Cox-Snell R-squared, conservative default
Z_95: Final = 1.959964
PROXY_DEFINITION: Final = (
    "self-reported: systemic steroids more than usual, emergency visit or admission (weekly "
    "questionnaire); not clinician-confirmed, course length not recorded"
)
MODERATE_NOT_COUNTED: Final = (
    "not counted: AAMOS-00 records usual symptoms and reliever puffs, not change from baseline; "
    "the pulmonologist defines what deterioration counts"
)
PEF_PROXY_DEFINITION: Final = (
    "proxy: peak flow below 80% of the participant's stated best on at least 2 consecutive days "
    "(NAEPP EPR-3 2007 yellow zone); not clinician-confirmed"
)
NOT_SUPPORTED: Final = (
    "model development is not supported: AAMOS-00 has fewer independent events than the Riley "
    "criteria require (an acceptable, reportable conclusion)"
)

Row = dict[str, str]


def read_csv(path: Path) -> list[Row]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


MISSING: Final = frozenset({"", "NA"})


def number(value: str | None) -> float | None:
    """A value from the CSV, or None when it is missing ("NA" or blank in AAMOS-00)."""
    return None if value is None or value.strip() in MISSING else float(value)


@dataclass(frozen=True, slots=True)
class Event:
    user: str
    day: int
    kind: str  # "oral_steroids_more_than_usual" | "emergency_visit" | "hospital_admission"


def weekly_events(weekly: Sequence[Row]) -> list[Event]:
    """Self-reported severe events from the weekly questionnaire, dated as precisely as possible."""
    events = []
    for row in weekly:
        user, day = row["user_key"], int(row["date"])
        for column, kind in (
            ("weekly_er", "emergency_visit"),
            ("weekly_hospital", "hospital_admission"),
        ):
            value = number(row[column])
            if value is not None and value < 0:  # -k means k days ago
                events.append(Event(user, day + int(value), kind))
        if number(row["weekly_oral"]) == ORAL_MORE_THAN_USUAL:
            events.append(Event(user, day - 1, "oral_steroids_more_than_usual"))  # within the week
    return sorted(events, key=lambda e: (e.user, e.day, e.kind))


def episodes(events: Sequence[Event], gap: int = EPISODE_GAP_DAYS) -> dict[str, list[int]]:
    """Per participant, the first day of each independent episode."""
    days: defaultdict[str, list[int]] = defaultdict(list)
    for event in events:
        days[event.user].append(event.day)
    found: dict[str, list[int]] = {}
    for user, user_days in days.items():
        starts: list[int] = []
        last: int | None = None
        for day in sorted(set(user_days)):
            if last is None or day - last >= gap:
                starts.append(day)
            last = day
        found[user] = starts
    return found


def _days(rows: Sequence[Row]) -> dict[str, set[int]]:
    found: defaultdict[str, set[int]] = defaultdict(set)
    for row in rows:
        found[row["user_key"]].add(int(row["date"]))
    return found


def coverage(info: Sequence[Row], sources: Mapping[str, Sequence[Row]]) -> dict[str, object]:
    """Share of each participant's phase-2 days with data from each source (median, range)."""
    span = {r["user_key"]: int(r["phase2_end"]) - int(r["phase2_start"]) + 1 for r in info}
    result: dict[str, object] = {}
    for name, rows in sources.items():
        days = _days(rows)
        shares = [len(days.get(user, set())) / span[user] for user in span if span[user] > 0]
        result[name] = {
            "patient_days": sum(len(d) for d in days.values()),
            "participants_with_data": sum(1 for user in span if days.get(user)),
            "median_share_of_days": round(statistics.median(shares), 3),
            "min_share": round(min(shares), 3),
            "max_share": round(max(shares), 3),
        }
    return result


def pef_proxy_events(info: Sequence[Row], peakflow: Sequence[Row]) -> list[Event]:
    """Days starting a run of at least 2 consecutive days below 80% of the stated best."""
    best = {
        r["user_key"]: b for r in info if (b := number(r.get("pef_best"))) is not None and b > 0
    }
    low: defaultdict[str, set[int]] = defaultdict(set)
    for row in peakflow:
        value, user = number(row.get("pef_max")), row["user_key"]
        if value is not None and user in best and value < PEF_PROXY_SHARE * best[user]:
            low[user].add(int(row["date"]))
    events = []
    for user, days in low.items():
        for day in sorted(days):
            run = all(day + k in days for k in range(PEF_PROXY_DAYS))
            if run and day - 1 not in days:
                events.append(Event(user, day, "peak_flow_proxy"))
    return sorted(events, key=lambda e: (e.user, e.day))


def pef_vs_best(info: Sequence[Row], peakflow: Sequence[Row]) -> dict[str, object]:
    """Peak flow as a share of the participant's own stated best (descriptive, no threshold)."""
    best = {
        r["user_key"]: b for r in info if (b := number(r.get("pef_best"))) is not None and b > 0
    }
    readings = [(r["user_key"], v) for r in peakflow if (v := number(r.get("pef_max"))) is not None]
    shares = [value / best[user] for user, value in readings if user in best]
    implausible = sum(1 for _, value in readings if not 50 <= value <= 900)
    deciles = statistics.quantiles(shares, n=10) if len(shares) >= 10 else []
    return {
        "readings": len(shares),
        "participants_with_stated_best": len(best),
        "median_share_of_best": round(statistics.median(shares), 3) if shares else None,
        "deciles_share_of_best": [round(d, 3) for d in deciles],
        "readings_outside_50_900_l_min": implausible,
    }


@dataclass(frozen=True, slots=True)
class SampleSize:
    """Riley et al. (BMJ 2020) minimum sample size for a binary-outcome prediction model."""

    prevalence: float
    parameters: int
    max_r2_cs: float
    anticipated_r2_cs: float
    n_shrinkage: int  # criterion 1: expected shrinkage at least 0.9
    n_optimism: int  # criterion 2: R-squared optimism at most 0.05
    n_intercept: int  # criterion 3: outcome proportion estimated within +-0.05
    required_n: int
    required_events: int


def riley_sample_size(
    prevalence: float, parameters: int, r2_share: float = R2_SHARE_OF_MAX
) -> SampleSize:
    if not 0 < prevalence < 1 or parameters < 1 or not 0 < r2_share < 1:
        raise ValueError("need 0 < prevalence < 1, parameters >= 1 and 0 < r2_share < 1")
    phi = prevalence
    null_log_likelihood = phi * math.log(phi) + (1 - phi) * math.log(1 - phi)  # per observation
    max_r2 = 1 - math.exp(2 * null_log_likelihood)
    r2 = r2_share * max_r2
    n1 = parameters / ((TARGET_SHRINKAGE - 1) * math.log(1 - r2 / TARGET_SHRINKAGE))
    shrinkage = r2 / (r2 + OPTIMISM_DELTA * max_r2)
    n2 = parameters / ((shrinkage - 1) * math.log(1 - r2 / shrinkage))
    n3 = (Z_95 / INTERCEPT_MARGIN) ** 2 * phi * (1 - phi)
    sizes = [math.ceil(n) for n in (n1, n2, n3)]
    required = max(sizes)
    return SampleSize(
        round(phi, 4),
        parameters,
        round(max_r2, 4),
        round(r2, 4),
        sizes[0],
        sizes[1],
        sizes[2],
        required,
        math.ceil(required * phi),
    )


def outcome_days(
    daily: Sequence[Row], starts: dict[str, list[int]], horizon: int = HORIZON_DAYS
) -> tuple[int, int]:
    """(participant-days with a daily questionnaire, those followed by an episode start within
    ``horizon`` days)."""
    days = _days(daily)
    total = positive = 0
    for user, user_days in days.items():
        user_starts = starts.get(user, [])
        for day in user_days:
            total += 1
            positive += any(day < s <= day + horizon for s in user_starts)
    return total, positive


def audit(data: Path) -> dict[str, object]:
    info = read_csv(data / "anonym_aamos00_patient_info.csv")
    weekly = read_csv(data / "anonym_aamos00_weeklyquestionnaire.csv")
    sources = {
        "daily_questionnaire": read_csv(data / "anonym_aamos00_dailyquestionnaire.csv"),
        "weekly_questionnaire": weekly,
        "peak_flow": read_csv(data / "anonym_aamos00_peakflow.csv"),
        "smart_inhaler": read_csv(data / "anonym_aamos00_smartinhaler.csv"),
        "environment": read_csv(data / "anonym_aamos00_environment.csv"),
    }
    events = weekly_events(weekly)
    found = episodes(events)
    total = sum(len(v) for v in found.values())
    pef_events = pef_proxy_events(info, sources["peak_flow"])
    pef_found = episodes(pef_events)
    participant_days, positive_days = outcome_days(sources["daily_questionnaire"], found)
    size = (
        riley_sample_size(positive_days / participant_days, len(CANDIDATE_FEATURES))
        if 0 < positive_days < participant_days
        else None
    )
    # One episode marks up to 7 outcome days, and days of one person are correlated, so the
    # event count compared with the requirement is the independent episodes, not outcome days.
    supported = (
        size is not None and participant_days >= size.required_n and total >= size.required_events
    )
    per_participant = sorted((len(found.get(r["user_key"], [])) for r in info), reverse=True)
    kinds: defaultdict[str, int] = defaultdict(int)
    for event in events:
        kinds[event.kind] += 1
    follow_up = [int(r["phase2_end"]) - int(r["phase2_start"]) + 1 for r in info]
    severity: defaultdict[str, int] = defaultdict(int)
    for row in info:
        severity[row["severity"]] += 1
    return {
        "step": "0.16",
        "dataset": "AAMOS-00, doi:10.7488/ds/3775 (CC BY 4.0, source register S9)",
        "participants": len(info),
        "follow_up_days": {
            "median": statistics.median(follow_up),
            "min": min(follow_up),
            "max": max(follow_up),
        },
        "self_reported_severity": dict(sorted(severity.items())),
        "coverage": coverage(info, sources),
        "primary_outcome_proxy": {
            "definition": PROXY_DEFINITION,
            "event_reports": dict(sorted(kinds.items())),
            "independent_episodes": total,
            "participants_with_episode": sum(1 for v in found.values() if v),
            "episodes_per_participant": per_participant,
            "independent_episodes_conservative": sum(
                len(v) for v in episodes(events, CONSERVATIVE_GAP_DAYS).values()
            ),
            "weekly_reports": len(weekly),
            "missing_steroid_answers": sum(1 for r in weekly if number(r["weekly_oral"]) is None),
        },
        "moderate_events": MODERATE_NOT_COUNTED,
        "peak_flow_proxy": {
            "definition": PEF_PROXY_DEFINITION,
            "independent_episodes": sum(len(v) for v in pef_found.values()),
            "participants_with_episode": sum(1 for v in pef_found.values() if v),
        },
        "peak_flow_vs_stated_best": pef_vs_best(info, sources["peak_flow"]),
        "feasibility": {
            "method": "Riley et al. BMJ 2020 (pmsampsize), binary outcome",
            "candidate_predictors": len(CANDIDATE_FEATURES),
            "unit": "participant-day with a daily questionnaire",
            "outcome": f"severe-proxy episode starting within {HORIZON_DAYS} days",
            "participant_days": participant_days,
            "outcome_days": positive_days,
            "independent_events": total,
            "events_compared": "independent episodes (outcome days overlap within an episode)",
            "participants": len(info),
            "required": asdict(size) if size is not None else None,
            "model_development_supported": supported,
        },
    }


def render(summary: dict[str, object]) -> str:
    f = summary.get("feasibility")
    proxy = summary.get("primary_outcome_proxy")
    follow = summary.get("follow_up_days")
    pef = summary.get("peak_flow_proxy")
    if not (
        isinstance(f, dict)
        and isinstance(proxy, dict)
        and isinstance(follow, dict)
        and isinstance(pef, dict)
    ):
        raise TypeError("audit summary is malformed")
    required = f["required"]
    if isinstance(required, dict):
        need = (
            f"at least {required['required_n']} participant-days with "
            f"{required['required_events']} events (outcome rate {required['prevalence']})"
        )
    else:
        need = "not computable (no outcome days)"
    verdict = (
        "the data meet the Riley criteria for an exploratory model"
        if f["model_development_supported"]
        else NOT_SUPPORTED
    )
    return (
        "# AAMOS-00 feasibility check (Step 0.16; Paper 2)\n\n"
        "Generated by `python -m risk.aamos_audit`; aggregate figures only. Engine C was removed\n"
        "from the FYP on 2026-11-25 (DEC-17); this is reported in Paper 2. Full figures:\n"
        "[`aamos00_audit.json`](aamos00_audit.json).\n\n"
        f"- Participants: {summary['participants']}; follow-up median {follow['median']} days "
        f"(range {follow['min']}-{follow['max']}).\n"
        f"- Severe events (self-reported proxy): {proxy['independent_episodes']} independent "
        f"episodes in {proxy['participants_with_episode']} participants (7-day rule); "
        f"{proxy['independent_episodes_conservative']} when reports in consecutive weeks are "
        "merged. Per participant: "
        f"{', '.join(str(n) for n in proxy['episodes_per_participant'])}.\n"
        f"- Moderate events: {summary['moderate_events']}.\n"
        f"- Peak-flow proxy: {pef['independent_episodes']} episodes in "
        f"{pef['participants_with_episode']} participants ({pef['definition']}).\n"
        f"- Sample size (Riley et al. 2020, {f['candidate_predictors']} predictors): {need}; "
        f"AAMOS-00 has {f['participant_days']} participant-days and {f['outcome_days']} outcome "
        f"days, but these come from only {f['independent_events']} independent episodes in "
        f"{f['participants']} people (one episode marks up to {HORIZON_DAYS} outcome days, and "
        "days of one person are not independent), so the episodes are the event count.\n"
        f"- Verdict: {verdict}.\n\n"
        "Acknowledgement (requested by the depositors): these data were contributed by the\n"
        "participants of the AAMOS-00 study as part of Kevin Tsang's PhD developed at the Usher\n"
        "Institute at the University of Edinburgh under the supervision of Dr Syed Ahmar Shah,\n"
        "Prof. Hilary Pinnock, and Prof. Andrew Wilson; and in collaboration with Dr Dario Salvi\n"
        "and the Mobistudy team based at Malmo University.\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit the AAMOS-00 dataset (Step 0.16).")
    parser.add_argument("--data", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    summary = audit(Path(str(args.data)))
    out = Path(str(args.out))
    out.mkdir(parents=True, exist_ok=True)
    (out / "aamos00_audit.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    (out / "aamos00_audit.md").write_text(render(summary), encoding="utf-8", newline="\n")
    print(json.dumps(summary["feasibility"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
