"""The clinical rule table stays honest: nothing clinical is filled in before sign-off.

Master Plan Section 5.2: all clinical values start as PENDING_CLINICIAN_REVIEW and only the
pulmonologist sets and signs them. Emergency rules run first with no network and no language
model. Every referenced template exists. No forbidden claim wording appears (Section 14).

The table is parsed into strict models (unknown fields are rejected), so its structure is
checked as a whole, not field by field.
"""

import re
from pathlib import Path
from typing import Literal

import pytest
import yaml
from pydantic import BaseModel, ConfigDict

RULE_TABLE = Path(__file__).resolve().parents[1] / "rules" / "rule_table_v0.yaml"
PENDING = "PENDING_CLINICIAN_REVIEW"
FORBIDDEN_CLAIMS = (
    "you have tb",
    "detects tb",
    "diagnoses",
    "cures",
    "prevents attacks",
    "guaranteed",
    "lung health %",
    "your dose",
    "safe to go",
    "first in pakistan",
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SignOff(_Strict):
    reviewer: str | None
    signed_at: str | None
    regulatory_impact_note: str | None


class Template(_Strict):
    id: str
    purpose: str
    text_en: str
    text_ur: str


class Rule(_Strict):
    id: str
    title: str
    priority: int
    plan_refs: list[str]
    safety_cases: list[str]
    applies_when: str
    action: str
    abstention: str
    templates: list[str]
    needs_network: bool
    uses_llm: bool
    values: dict[str, str]


class RuleTable(_Strict):
    version: str
    status: Literal["draft", "signed"]
    pending_marker: str
    sign_off: SignOff
    templates: list[Template]
    rules: list[Rule]


@pytest.fixture(scope="module")
def table() -> RuleTable:
    return RuleTable.model_validate(yaml.safe_load(RULE_TABLE.read_text(encoding="utf-8")))


def test_the_draft_is_unsigned_and_marked_pending(table: RuleTable) -> None:
    assert table.status == "draft"
    assert table.pending_marker == PENDING
    assert table.sign_off == SignOff(reviewer=None, signed_at=None, regulatory_impact_note=None)


def test_rule_ids_are_unique_and_every_rule_cites_safety_cases(table: RuleTable) -> None:
    ids = [rule.id for rule in table.rules]
    assert len(ids) == len(set(ids))
    for rule in table.rules:
        assert re.fullmatch(r"[A-Z]{2,3}-\d{3}", rule.id)
        assert rule.safety_cases, rule.id
        assert all(re.fullmatch(r"S\d{1,2}[ab]?", case) for case in rule.safety_cases)


def test_no_clinical_value_or_text_is_filled_in_before_sign_off(table: RuleTable) -> None:
    if table.status != "draft":
        pytest.skip("signed tables are checked by the sign-off tests")
    for rule in table.rules:
        assert all(value == PENDING for value in rule.values.values()), rule.id
    for template in table.templates:
        assert template.text_en == PENDING, template.id
        assert template.text_ur == PENDING, template.id


@pytest.mark.safety_case("S30")
def test_emergency_rules_run_first_without_network_or_language_model(table: RuleTable) -> None:
    emergency = [rule for rule in table.rules if rule.id.startswith("EMG-")]
    others = [rule for rule in table.rules if not rule.id.startswith("EMG-")]
    assert emergency
    for rule in emergency:
        assert rule.priority == 0
        assert rule.priority < min(other.priority for other in others)
        assert rule.needs_network is False
        assert "TPL-EMERGENCY" in rule.templates


def test_no_rule_uses_the_language_model(table: RuleTable) -> None:
    assert all(rule.uses_llm is False for rule in table.rules)


def test_every_referenced_template_exists_and_every_template_is_used(table: RuleTable) -> None:
    defined = {template.id for template in table.templates}
    referenced = {name for rule in table.rules for name in rule.templates}
    assert referenced <= defined
    assert defined <= referenced


def test_no_forbidden_claim_wording(table: RuleTable) -> None:
    text = table.model_dump_json().lower()
    for phrase in FORBIDDEN_CLAIMS:
        assert phrase not in text, phrase
