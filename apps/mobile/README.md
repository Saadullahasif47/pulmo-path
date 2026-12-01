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

## Demo APK (EAS Build)

The app is called **Pulmo Path** on the phone. `app.config.js` reads two build settings from
the environment: `LUNGGUARD_API_URL` (`lan` means this laptop's Wi-Fi address) and
`LUNGGUARD_SANDBOX=1` (demo build). Without them the build is an ordinary one: HTTPS only, no
Research Lab.

- Laptop demo with Expo Go: put both settings in `apps/mobile/.env.local` (git-ignored), then
  `npx expo start` (add `--offline` when there is no internet).
- Installable demo APK: `npx eas-cli login` once (your own Expo account), then from
  `apps/mobile` run `npx eas-cli build -p android --profile demo`. The APK shows a "Demo
  server" box on the first screen: type the laptop's address on the venue Wi-Fi or phone
  hotspot (for example `192.168.43.20:8000`). The phone remembers it.
