# services/tb

Isolated TB research service: inference, quality gate, model registry and tests
([ADR-002](../../docs/adr/ADR-002-tb-service-boundary.md)). It owns the separate research
database (schema design SD-1) and is reached only through its versioned HTTP API.
`TB_FEATURE_ENABLED` stays `false` until gate G9.
