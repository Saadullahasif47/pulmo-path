# ADR-001: Modular monolith for the main backend

| Field | Value |
| --- | --- |
| Status | Accepted |
| Date | 2026-11-19 |
| Plan reference | Engineering Constitution rules 1–3; Section 3 (Architectural Law 1, 6); Section 9 |

## Context

LungGuard has one developer. The main backend handles authentication, authorization, consent,
air-quality ingestion, planning, the asthma companion, the lung profile and reports. Separate
services would add deployment, networking, versioning and failure modes that one person cannot
run safely, with no measured need for them.

## Decision

1. The main backend is **one FastAPI application** (`services/api`), deployed as one unit, with
   one primary PostgreSQL database.
2. Inside it, code is split into **domains**: auth, consent, air, planner, asthma, lungprofile,
   reports, research (schema design SD-3). Each domain has:
   - `service.py`: its public interface, the only thing other domains may call;
   - `engine.py`: pure, framework-free logic (no database, HTTP or ORM imports);
   - `repo.py`: database access for that domain's own tables;
   - `schemas.py`: Pydantic request and response models.
3. **Layers.** Routers handle transport only; services orchestrate; engines decide. No business
   or clinical logic in routers, screens or ORM models. ORM entities are never returned from
   routes.
4. **No cross-domain shortcuts.** No domain imports another domain's `repo.py` or `engine.py`,
   and there are no circular imports. External APIs are reached only through
   `integrations/` adapters.
5. Celery workers run the same codebase as background processes, not as separate services.
6. The **only** pre-approved separate application is the TB research service (ADR-002).

## Consequences

- One deploy, one migration history and one place to look for each concern.
- Domain boundaries are enforced by review and, from Stage 1, by an import-rule check in CI. A
  boundary violation fails the build.
- Any new service, queue, database, cache or framework needs a new ADR and a measured need
  (Engineering Constitution rule 1). Microservices and Kubernetes are out of scope for v1.
