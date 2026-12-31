from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def is_mssql() -> bool:
    return make_url(settings.database_url).get_backend_name() == "mssql"


def _build_engine():
    if is_mssql():
        return create_engine(
            settings.database_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_pre_ping=True,
            fast_executemany=True,
        )
    return create_engine(settings.database_url, pool_pre_ping=True)


engine = _build_engine()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_database() -> None:
    if not is_mssql():
        return
    url = make_url(settings.database_url)
    name = url.database
    master = create_engine(url.set(database="master"), isolation_level="AUTOCOMMIT")
    try:
        with master.connect() as conn:
            conn.exec_driver_sql(
                f"IF DB_ID(N'{name}') IS NULL CREATE DATABASE [{name}] COLLATE Latin1_General_100_CI_AI"
            )
    finally:
        master.dispose()
