# ADR-003: Authentication, sessions and MFA

| Field | Value |
| --- | --- |
| Status | Accepted |
| Date | 2026-11-24 |
| Plan reference | Section 10.3 (Stage 1 items 1–3); Section 11 items 4–10, 12, 13; Section 13.2 |

## Context

Stage 1 needs phone OTP and email/password sign-in, MFA for privileged grants, device sessions
with refresh rotation and reuse detection, revocable devices and rate limits (Section 11 items
5–8). Authorization is enforced twice: by the service layer and by PostgreSQL row-level security,
which reads the acting user from `app.user_id` (schema design Section 4). Revoking a device,
deleting an account or expiring a session must take effect at once (Section 11 item 10).

## Decision

1. **Identities.** Phone number (E.164) with a one-time code is the main sign-in; email with a
   password is the second. A user row is created on the first verified code or on registration.
   Only accounts with `status = 'active'` can sign in.
2. **Passwords** are hashed with Argon2id (`argon2-cffi`, RFC 9106 low-memory parameters) and
   rehashed when the parameters change. Length 10–128 characters.
3. **One-time codes** have 6 random digits, expire after 5 minutes and work once (Section 11
   item 5). Only an HMAC of the code is stored, in Redis, keyed by an HMAC of the phone number;
   5 wrong attempts void the code. Sending is rate-limited per number and per IP address, and the
   response never reveals whether a number is registered.
4. **SMS** goes through a provider-neutral `SmsSender`. The console sender exists for
   development only; staging and production refuse to start without a configured provider. The
   provider itself is chosen by Saad (account and budget); the plan's provider table says
   "selected in Stage 1".
5. **Access tokens** are JWTs (HS256, `kid` header, issuer and audience pinned, 10-minute
   lifetime) carrying the user and device-session IDs. Every request also checks that the device
   session is active and unexpired and that the account is active, so revocation is immediate;
   the short lifetime only limits exposure if a token leaks.
6. **Refresh tokens** are 256-bit random values, returned once and stored only as SHA-256
   hashes. Each use rotates the token. A presented token that was already used is reuse: the
   session is revoked and the event audited. Sessions end after 30 days at the latest.
7. **MFA** is TOTP (RFC 6238: SHA-1, 6 digits, 30-second steps, ±1 step), mandatory for
   `platform_admin`, `clinical_reviewer`, `clinic_admin` and `clinician` (Section 11 item 6). The
   secret is encrypted with AES-256-GCM under `FIELD_ENCRYPTION_KEY`, with its key ID stored
   beside it (Section 11 item 3). A used step is recorded so a code cannot be replayed. A
   session proves MFA once (`mfa_verified_at`); privileged endpoints require it.
8. **Database access** runs each request in one transaction as the runtime role
   `lungguard_api`, with `app.user_id` set by `set_config(..., true)`, so RLS applies to every
   query and the setting cannot leak to the next request.
9. **Rate limits** are fixed windows counted in Redis: sign-in endpoints per IP address and per
   identifier, and the general API per session. The numbers are project targets in
   `app/core/config.py`, re-set after the first load baseline (Section 15.4). The address is the
   connection's peer, so deployment behind a proxy must pass the client address through trusted
   proxy headers (for example uvicorn `--proxy-headers` with `--forwarded-allow-ips`), or every
   client shares the proxy's limit.
10. **Secrets** (`SECRET_KEY`, `JWT_SIGNING_KEY` with `JWT_KEY_ID`, `FIELD_ENCRYPTION_KEY` with
    `FIELD_ENCRYPTION_KEY_ID`) are required outside development. Section 13.2 names
    `JWT_SIGNING_KEY_REF` and `FIELD_ENCRYPTION_KEY_REF`; deployment resolves the key-vault
    reference and passes the value, so the application reads the value and its key ID only. In
    development, missing keys are replaced by random per-process keys, so tokens do not survive a
    restart there.

## Consequences

- No new service: Redis and PostgreSQL already exist (ADR-001). New libraries: `argon2-cffi`,
  `PyJWT` and `cryptography`.
- Migration 0007 adds the columns and tables this needs: `refresh_token_uses`, session expiry,
  MFA and revocation fields, encrypted TOTP fields and versioned `consent_documents`.
- Each access-token check costs one primary-key lookup of the device session. That is accepted
  for immediate revocation.
