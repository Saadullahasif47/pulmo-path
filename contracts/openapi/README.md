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
