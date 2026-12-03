"""API key creation.

[FR-03] Citations: SPEC.md:104-105.
"""
# pragma: no error-handling -- errors propagate by design to session_scope and the app-level exception handlers (errors.py, error_handlers.py)
import secrets
import uuid

from taskq_api.repository.session import DbSession
from taskq_api.models.api_key import ApiKey
from taskq_api.repository import api_keys as repo
from taskq_api.service.auth import hash_key


def create_key(session: DbSession, scope: str) -> str:
    """Store the SHA-256 of a fresh key and return the plaintext (shown once). [FR-03]"""
    plaintext = "tq-" + secrets.token_urlsafe(32)
    repo.add(session, ApiKey(
        id=str(uuid.uuid4()),
        key_hash=hash_key(plaintext),
        scope=scope,
    ))
    session.commit()
    return plaintext
