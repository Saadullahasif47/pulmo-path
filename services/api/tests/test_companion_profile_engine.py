"""Respiratory profile rules: EPA sensitive groups and the WHO TB symptom screen."""

import pytest

from app.domains.companion.engine import (
    LUNG_OR_HEART,
    TB_SIGNS,
    sensitive_group,
    tb_test_advised,
)


@pytest.mark.parametrize(
    ("conditions", "expected"),
    [
        ([], False),
        (["diabetes"], False),
        (["asthma"], True),
        (["heart_disease"], True),
        (["diabetes", "post_tb_lung_disease"], True),
    ],
)
def test_lung_or_heart_disease_puts_a_person_in_the_sensitive_group(
    conditions: list[str], expected: bool
) -> None:
    assert sensitive_group(conditions) is expected  # type: ignore[arg-type]  # literal codes


def test_every_lung_and_heart_condition_counts_and_diabetes_alone_does_not() -> None:
    assert "diabetes" not in LUNG_OR_HEART
    assert {"asthma", "copd", "heart_disease", "post_tb_lung_disease"} <= LUNG_OR_HEART


@pytest.mark.parametrize("sign", sorted(TB_SIGNS))
def test_any_who_tb_sign_advises_a_test(sign: str) -> None:
    assert tb_test_advised([sign]) is True  # type: ignore[list-item]  # literal codes


def test_ordinary_symptoms_alone_do_not_advise_a_tb_test() -> None:
    assert tb_test_advised(["cough", "wheeze", "breathlessness", "phlegm"]) is False
    assert tb_test_advised([]) is False
