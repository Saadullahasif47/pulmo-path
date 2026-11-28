"""The X-ray-processing consent check used by Lung Check uploads, as the runtime role
(``-m integration``). Documents are fixtures, not real consent texts."""

import asyncio
import hashlib
import secrets
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.principal import Principal
from app.domains.consent.service import ConsentService
from tests.auth.conftest import AuthWorld
from tests.auth.test_authorization import _sign_in
from tests.db import database_url

pytestmark = pytest.mark.integration

API = "/api/v1"


def _publish_xray_terms(world: AuthWorld) -> str:
    version = f"x-{secrets.token_hex(4)}"
    body = "Fixture X-ray processing text (not a real consent)."
    world.owner_sql(
        "INSERT INTO consent_documents (consent_type, version, language, title, body, "
        "body_sha256, status, published_at) VALUES ('xray_processing', :version, 'en-PK', "
        "'X-ray', :body, :sha, 'published', :at)",
        version=version,
        body=body,
        sha=hashlib.sha256(body.encode()).hexdigest(),
        at=datetime.now(UTC),
    )
    return version


def _has_grant(user_id: str) -> bool:
    async def run() -> bool:
        engine = create_async_engine(database_url("API_ROLE_DATABASE_URL"), poolclass=NullPool)
        try:
            principal = Principal(uuid.UUID(user_id), uuid.uuid4(), mfa_verified=False)
            return await ConsentService(engine).has_active_grant(principal, "xray_processing")
        finally:
            await engine.dispose()

    return asyncio.run(run())


def test_only_a_current_grant_counts_and_only_for_its_owner(auth_world: AuthWorld) -> None:
    client = auth_world.client
    version = _publish_xray_terms(auth_world)
    alice, bob = _sign_in(auth_world), _sign_in(auth_world)
    decision = {
        "consent_type": "xray_processing",
        "document_version": version,
        "language": "en-PK",
    }

    assert _has_grant(alice.id) is False
    granted = client.post(
        f"{API}/me/consents", headers=alice.headers, json={**decision, "granted": True}
    )
    client.post(f"{API}/me/consents", headers=bob.headers, json={**decision, "granted": False})

    assert granted.status_code == 201
    assert _has_grant(alice.id) is True
    assert _has_grant(bob.id) is False  # declined
    withdraw = f"{API}/me/consents/{granted.json()['id']}/withdraw"
    assert client.post(withdraw, headers=alice.headers).status_code == 204
    assert _has_grant(alice.id) is False
