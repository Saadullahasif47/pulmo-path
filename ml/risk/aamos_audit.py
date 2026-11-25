"""AAMOS-00 data audit for the optional Engine C (Step 0.16; plan Section 5.3; DEC-16, DEC-17).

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
- the secondary outcome (DEC-17) needs action-plan zones signed by a clinician. AAMOS-00 has none,
  so it is reported as not definable; peak flow as a share of the participant's own stated best
  is described, with no threshold applied;
- events per candidate feature, the usual feasibility check for a regression model. "Too few
  events to train a deployable model" is an acceptable conclusion (plan 5.3 item 11).

Dates in AAMOS-00 are days after each participant started phase 2.
"""

import argparse
import csv
import json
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
EVENTS_PER_FEATURE_RULE: Final = 10  # rule of thumb for logistic regression (Peduzzi 1996)
ORAL_MORE_THAN_USUAL: Final = 3
PROXY_DEFINITION: Final = (
    "self-reported: systemic steroids more than usual, emergency visit or admission (weekly "
    "questionnaire); not clinician-confirmed, course length not recorded"
)
SECONDARY_NOT_DEFINABLE: Final = (
    "not definable: AAMOS-00 has no clinician-signed action-plan zones (DEC-17)"
)
TOO_FEW_EVENTS: Final = (
    "too few independent events to train a deployable model (an acceptable, reportable "
    "conclusion, plan 5.3 item 11)"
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
class Feasibility:
    independent_episodes: int
    participants_with_episode: int
    candidate_features: int
    events_per_feature: float
    meets_rule_of_thumb: bool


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
    feasibility = Feasibility(
        independent_episodes=total,
        participants_with_episode=sum(1 for v in found.values() if v),
        candidate_features=len(CANDIDATE_FEATURES),
        events_per_feature=round(total / len(CANDIDATE_FEATURES), 2),
        meets_rule_of_thumb=total >= EVENTS_PER_FEATURE_RULE * len(CANDIDATE_FEATURES),
    )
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
            "participants_with_episode": feasibility.participants_with_episode,
            "independent_episodes_conservative": sum(
                len(v) for v in episodes(events, CONSERVATIVE_GAP_DAYS).values()
            ),
            "weekly_reports": len(weekly),
            "missing_steroid_answers": sum(1 for r in weekly if number(r["weekly_oral"]) is None),
        },
        "secondary_outcome": SECONDARY_NOT_DEFINABLE,
        "peak_flow_vs_stated_best": pef_vs_best(info, sources["peak_flow"]),
        "feasibility": asdict(feasibility),
    }


def render(summary: dict[str, object]) -> str:
    f = summary["feasibility"]
    proxy = summary["primary_outcome_proxy"]
    follow = summary["follow_up_days"]
    if not isinstance(f, dict) or not isinstance(proxy, dict) or not isinstance(follow, dict):
        raise TypeError("audit summary is malformed")
    verdict = (
        "enough events for an exploratory regression model"
        if f["meets_rule_of_thumb"]
        else TOO_FEW_EVENTS
    )
    return (
        "# AAMOS-00 audit (Step 0.16)\n\n"
        "Generated by `python -m risk.aamos_audit`; aggregate figures only. Optional Engine C\n"
        "research, outside the FYP core. Full figures:\n"
        "[`aamos00_audit.json`](aamos00_audit.json).\n\n"
        f"- Participants: {summary['participants']}; follow-up median {follow['median']} days "
        f"(range {follow['min']}-{follow['max']}).\n"
        f"- Primary outcome (proxy only): {f['independent_episodes']} independent episodes in "
        f"{f['participants_with_episode']} participants; {f['events_per_feature']} per candidate "
        f"feature ({f['candidate_features']} features; rule of thumb {EVENTS_PER_FEATURE_RULE}).\n"
        "- Conservative count (reports in consecutive weeks merged): "
        f"{proxy['independent_episodes_conservative']} episodes.\n"
        "- Episodes cluster in a few participants, so the effective sample is smaller still.\n"
        f"- Secondary outcome: {summary['secondary_outcome']}.\n"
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
    print(json.dumps(summary["feasibility"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
