"""Stubs for Section 12 safety cases S24-S41 that need features not built yet (Step 0.20).

Each stub names the case, the part still missing and the stage that builds it. It is skipped,
never passed, so CI output lists every pending case. When the feature is built, the stub is
replaced by a real test in the same change. Parts of these cases that already hold are proven by
the tests listed in docs/clinical/safety_case_register.md.
"""

import pytest


def _pending(reason: str) -> None:
    pytest.skip(f"PENDING: {reason}")


@pytest.mark.safety_case("S24")
def test_s24_out_of_order_entries_are_ordered_by_measured_time() -> None:
    _pending("ordering by measured time and zone recompute after sync (Stage 3, offline outbox)")


@pytest.mark.safety_case("S25")
def test_s25_clinician_sees_identity_and_share_before_any_write() -> None:
    _pending("identity and share shown, explicit confirmation, audit entry (Stage 3, clinic UI)")


@pytest.mark.safety_case("S26")
def test_s26_review_dates_and_session_timing_use_server_time() -> None:
    _pending("server time for review dates and sessions; device clock skew flagged (Stage 1/3)")


@pytest.mark.safety_case("S29")
def test_s29_a_late_push_is_shown_as_outdated() -> None:
    _pending("alerts past expires_at shown as outdated with current status (Stage 3, alerts)")


@pytest.mark.safety_case("S30")
def test_s30_outdated_plan_with_severe_symptoms_shows_emergency_first() -> None:
    _pending("rule engine applies EMG-001 before AP-002 at run time (Stage 3, Engine B)")


@pytest.mark.safety_case("S31")
def test_s31_no_action_plan_gives_general_guidance_with_limited_certainty() -> None:
    _pending("AP-003 applied by the rule engine, no invented zones (Stage 3, Engine B)")


@pytest.mark.safety_case("S32")
def test_s32_an_implausible_entry_is_held_for_confirmation() -> None:
    _pending("entries outside the clinician-set range held until confirmed (Stage 3, PEF-001)")


@pytest.mark.safety_case("S33")
def test_s33_text_that_passed_validation_is_audited_by_sampling() -> None:
    _pending("sampled audit of validator-passed text and clinician review (Stage 3, explain)")


@pytest.mark.safety_case("S34")
def test_s34_emergency_screen_is_restored_after_app_restart() -> None:
    _pending("emergency flow state restored on reopen (Stage 3, mobile)")


@pytest.mark.safety_case("S35")
def test_s35_offline_cached_air_data_shows_its_age() -> None:
    _pending("data age shown and comparison withheld beyond the limit on the phone (Stage 3)")


@pytest.mark.safety_case("S36")
def test_s36_a_report_after_share_revocation_is_refused() -> None:
    _pending("report generation refused after revoked_at, with audit entry (reports domain)")


@pytest.mark.safety_case("S38")
def test_s38_lateral_or_paediatric_x_rays_are_rejected_by_the_quality_gate() -> None:
    _pending("view and out-of-distribution classifier in the quality gate (Stage 2, ML-4)")


@pytest.mark.safety_case("S41")
def test_s41_urdu_layout_is_checked_on_reference_devices() -> None:
    _pending("right-to-left and truncation layout tests on the reference phone (Stage 3)")
