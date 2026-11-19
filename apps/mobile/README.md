# apps/mobile

React Native + Expo app in strict TypeScript (Master Plan Section 9). Created in Step 0.12 part 3.

| Folder | Purpose |
| --- | --- |
| `app/` | Routes and navigation only |
| `src/features/` | auth, profile, lungcheck, lungprofile, air, planner, companion, sessions, reports |
| `src/design-system/` | Tokens, shared components, standard screen states |
| `src/api/` | Client generated from OpenAPI; never hand-edited |
| `src/sync/` | Encrypted durable outbox and sync worker |
| `src/storage/` | SecureStore and the local database |
| `src/templates/` | Bundled clinician-approved emergency and red-zone text (works offline) |
| `src/telemetry/` | Crash and performance reporting (no health data) |
| `src/i18n/` | en-PK, ur-PK (right-to-left), ur-Latn-PK |
