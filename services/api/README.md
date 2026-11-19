# services/api

The main backend: one FastAPI modular monolith ([ADR-001](../../docs/adr/ADR-001-modular-monolith.md)).
Created in Step 0.12 part 2.

| Folder | Purpose |
| --- | --- |
| `app/core/` | Config, logging, database session, security primitives |
| `app/authz/` | Grants, memberships, shares, caregiver links, RLS context |
| `app/domains/<domain>/` | auth, consent, air, planner, asthma, lungprofile, reports, research: `service.py` (public interface), `engine.py` (pure), `repo.py`, `schemas.py` |
| `app/explain/` | Templates, LLM wrapper, semantic validators |
| `app/integrations/` | openaq, open_meteo, punjab_epa, push and LLM adapters |
| `app/retention/` | Retention jobs and data-subject requests |
| `app/workers/` | Celery tasks |
| `app/routers/` | `/api/v1` transport only |
| `rules/` | `rule_table_vX.yaml`, sign-off records and CHANGELOG |
| `alembic/` | Main-database migrations (authoritative schema) |
| `tests/` | Unit, integration (real Postgres), authz and the safety library |
