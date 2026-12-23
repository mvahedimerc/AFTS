"""SQLAlchemy 2.x engine, transactional session manager, and PostgreSQL health probe."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker


def build_engine(database_url: str, *, echo: bool = False) -> Engine:
    """Create a pooled SQLAlchemy 2.x engine with connection liveness checks."""
    return create_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        future=True,
    )


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@contextmanager
def transaction_scope(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Execute work inside an explicit ACID transaction with rollback on error."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_health(engine: Engine | None) -> tuple[bool, str]:
    """Return (is_healthy, detail) without exposing credentials."""
    if engine is None:
        return False, "database_unconfigured"
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "ok"
    except Exception as exc:
        return False, f"database_unreachable:{type(exc).__name__}"
