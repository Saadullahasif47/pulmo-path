# services/tb

Isolated TB research service: inference, quality gate, model registry and tests
([ADR-002](../../docs/adr/ADR-002-tb-service-boundary.md)). It owns the separate research
database (schema design SD-1) and is reached only through its versioned HTTP API.
`TB_FEATURE_ENABLED` stays `false` until gate G9.

## Research database

`alembic/` holds the research database migrations (schemas `tb` and `research`). They run as the
research owner role; the service connects as `lungguard_tb`, which owns no tables and has no
DELETE. The main API's role `lungguard_api` has no access to this database.

```bash
RESEARCH_MIGRATION_DATABASE_URL=postgresql+asyncpg://lungguard_research_owner:...@127.0.0.1:5433/lungguard_research \
  uv run alembic -c services/tb/alembic.ini upgrade head
```
