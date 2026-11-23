# contracts/openapi

Generated OpenAPI schema for `/api/v1` (Master Plan Section 15.4, item 7).

- `openapi.v1.json` is produced by [`services/api/app/contract.py`](../../services/api/app/contract.py)
  and committed. A unit test fails when the code's schema differs from it.
- On every pull request, CI diffs this file against the base branch with `oasdiff` and fails on
  a breaking change. A breaking change needs `/api/v2` or a compatibility window.
- After an intended API change, regenerate and commit it (from the repository root):

  ```sh
  uv run --locked python -m app.contract
  ```

  CI also uploads the generated file as the `openapi-snapshot` artifact.

- The mobile API client in [`apps/mobile/src/api/generated`](../../apps/mobile/src/api/generated)
  is generated from this file with `@hey-api/openapi-ts` and committed. After changing the
  snapshot, regenerate it too:

  ```sh
  npm run api:generate --workspace @lungguard/mobile
  ```

  CI regenerates it and fails if the committed client differs (artifact `mobile-api-client`).

- The root `package.json` overrides `js-yaml` to 4.3.2 for `@hey-api/json-schema-ref-parser`,
  whose latest release (1.4.4) pins 4.2.0, which has high-severity denial-of-service advisories
  (GHSA-52cp-r559-cp3m, GHSA-5p4m-2wfm-xmqj, GHSA-2883-xcg3-v3hh). Remove the override once a
  release ships a fixed version.
