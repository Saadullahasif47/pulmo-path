# ADR-002: TB research service boundary

| Field | Value |
| --- | --- |
| Status | Accepted |
| Date | 2026-11-19 |
| Plan reference | Section 3 (Architectural Law 3, 5); Sections 2.1, 4.3, 5.4–5.10; schema design SD-1 |

## Context

The X-ray pipeline (Engine X) and the Research Lab engines (E, F, T) are research-only (Track B).
They use different data (images, research datasets), different dependencies (PyTorch, ONNX
Runtime) and a different approval path (gates G8 and G9). A defect or a dependency problem in
them must never affect the main app, and research data must stay physically separate
(Section 4.3 item 4; Section 11 item 18).

## Decision

1. Track B runs in a **separate application**, `services/tb`, with its own deployment, its own
   model registry and its own **research database** (`RESEARCH_DATABASE_URL`, schema design SD-1).
2. **The only way in is a versioned HTTP API** (`TB_SERVICE_URL`). The main API's `research`
   domain calls it through an integration adapter. There is no shared database connection and
   no shared code import.
3. **Feature flags gate every call.** `TB_FEATURE_ENABLED` stays `false` until G9, and
   `RESEARCH_LAB_ENABLED` is `true` only in sandbox builds. The main API refuses to call the
   service when the flags are off (S48, S58).
4. **Data that crosses the boundary:**
   - into the TB service: a de-identified image reference, never user identity;
   - back to the main API: the typed prediction contract (Section 5.7), with an opaque result
     reference stored in `lung_profiles.research_result_ref` (sandbox only, schema design F1).
5. Medical images live only in the encrypted R2 research bucket, referenced by ID (Architectural
   Law 5).
6. Models are loaded by an explicit approved alias (for example `research-current`), never
   "latest", and every result stores the immutable model version (Section 5.6).

## Consequences

- The main app runs and passes its tests with the TB service switched off.
- The TB service can use heavier ML dependencies without affecting the main API's lockfile or
  image.
- The contract between the two is tested on both sides. A breaking change needs a new API version.
