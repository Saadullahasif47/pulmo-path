"""Every safety case S24-S41 has a test, real or an explicit stub (Master Plan Step 0.20).

The check reads the test sources for ``safety_case("...")`` markers in both services, so a case
cannot silently lose its test. Unknown case IDs are rejected too.
"""

import re
from pathlib import Path

SERVICES = Path(__file__).resolve().parents[2]
TEST_DIRS = (SERVICES / "api" / "tests", SERVICES / "tb" / "tests")
MARKER = re.compile(r"safety_case\(\"(S\d{1,2}[ab]?)\"\)")

KNOWN_CASES = {"S1a", "S1b"} | {f"S{n}" for n in range(2, 61)}
REQUIRED_NOW = {f"S{n}" for n in range(24, 42)}  # Step 0.20 covers S24-S41


def _tagged_cases() -> set[str]:
    found: set[str] = set()
    for directory in TEST_DIRS:
        for path in directory.rglob("test_*.py"):
            if path.resolve() == Path(__file__).resolve():
                continue
            found.update(MARKER.findall(path.read_text(encoding="utf-8")))
    return found


def test_every_case_from_s24_to_s41_has_a_test_or_a_stub() -> None:
    missing = REQUIRED_NOW - _tagged_cases()
    assert not missing, f"safety cases without any test or stub: {sorted(missing)}"


def test_only_real_safety_case_ids_are_used() -> None:
    unknown = _tagged_cases() - KNOWN_CASES
    assert not unknown, f"unknown safety case ids: {sorted(unknown)}"
