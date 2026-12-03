"""API key persistence.

[FR-03] Citations: SPEC.md:104-106.
"""
# pragma: no error-handling -- DB errors propagate by design to session_scope (rollback then re-raise, FR-06) and the app-level handlers
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from taskq_api.models.api_key import ApiKey


def add(session: Session, key: ApiKey) -> ApiKey:
    """Insert a key row (flush only). [FR-03]"""
    session.add(key)
    session.flush()
    return key


def get_active_by_hash(session: Session, key_hash: str) -> Optional[ApiKey]:
    """Return the non-revoked key with this hash, else None. [FR-03]"""
    return session.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None)))
