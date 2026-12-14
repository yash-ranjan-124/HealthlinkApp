import os
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import column, create_engine, select, table
from sqlalchemy.orm import Session


@lru_cache
def engine():
    return create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True,
                         pool_timeout=3, connect_args={"connect_timeout": 3})


def session():
    if not os.getenv("DATABASE_URL"):
        raise HTTPException(503, "Service unavailable")
    with Session(engine()) as db:
        yield db


def current_revision(db: Session):
    version = table("alembic_version", column("version_num"))
    return db.scalar(select(version.c.version_num))
