"""Declarative base.

[FR-01] Citations: SPEC.md:304-312.
"""
# pragma: no error-handling -- declarations only (no I/O of their own)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models. [FR-01]"""
