"""The patient's respiratory profile in the app (decision log, 2026-11-29).

``respiratory_profiles`` (0002) already holds asthma and COPD status, smoking, other conditions
(``comorbidities``) and triggers. This adds what the app asks for as well: inhaler types (never a
dose), smoke exposure at home, and current symptoms with the time they were reported; and limits
every list to the app's own codes, so nothing free-text reaches the table.

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-29
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = (
    """
    ALTER TABLE respiratory_profiles
        ADD COLUMN inhalers TEXT[] NOT NULL DEFAULT '{}',
        ADD COLUMN smoke_exposure TEXT[] NOT NULL DEFAULT '{}',
        ADD COLUMN symptoms TEXT[] NOT NULL DEFAULT '{}',
        ADD COLUMN symptoms_reported_at TIMESTAMPTZ,
        ADD CONSTRAINT ck_respiratory_inhalers
            CHECK (inhalers <@ ARRAY['reliever', 'preventer']::TEXT[]),
        ADD CONSTRAINT ck_respiratory_smoke_exposure
            CHECK (smoke_exposure <@ ARRAY['secondhand_smoke', 'biomass_cooking']::TEXT[]),
        ADD CONSTRAINT ck_respiratory_symptoms
            CHECK (symptoms <@ ARRAY[
                'cough', 'breathlessness', 'wheeze', 'chest_tightness', 'phlegm',
                'cough_2_weeks_or_more', 'coughing_blood', 'fever', 'night_sweats', 'weight_loss'
            ]::TEXT[]),
        ADD CONSTRAINT ck_respiratory_symptoms_time
            CHECK (cardinality(symptoms) = 0 OR symptoms_reported_at IS NOT NULL),
        ADD CONSTRAINT ck_respiratory_comorbidities
            CHECK (comorbidities <@ ARRAY[
                'asthma', 'copd', 'bronchiectasis', 'post_tb_lung_disease',
                'interstitial_lung_disease', 'other_lung_disease', 'heart_disease', 'diabetes'
            ]::TEXT[]),
        ADD CONSTRAINT ck_respiratory_triggers
            CHECK (known_triggers <@ ARRAY[
                'smoke', 'dust', 'cold_air', 'exercise', 'strong_smells', 'pollen'
            ]::TEXT[])
    """,
)

DOWNGRADE = (
    """
    ALTER TABLE respiratory_profiles
        DROP CONSTRAINT ck_respiratory_triggers,
        DROP CONSTRAINT ck_respiratory_comorbidities,
        DROP COLUMN symptoms_reported_at,
        DROP COLUMN symptoms,
        DROP COLUMN smoke_exposure,
        DROP COLUMN inhalers
    """,
)


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
