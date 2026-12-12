"""Alembic 실행 환경. DB_DSN · DB_SCHEMA 환경변수로 접속하며 버전 표는 서비스 스키마 안에 둠."""
import os
import re
from logging.config import fileConfig

from sqlalchemy import Connection, create_engine, pool, text

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

_SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")


def _database_url() -> str:
    """DB_DSN(postgresql://...)을 SQLAlchemy psycopg 드라이버 주소로 바꿈. 값이 없으면 오류."""
    dsn = os.environ.get("DB_DSN")
    if not dsn:
        raise RuntimeError("DB_DSN 환경변수가 필요함")
    return dsn.replace("postgresql://", "postgresql+psycopg://", 1)


def _schema() -> str:
    """DB_SCHEMA 환경변수를 읽어 식별자 형식인지 확인함."""
    schema = os.environ.get("DB_SCHEMA", "")
    if not _SCHEMA_NAME.match(schema):
        raise RuntimeError("DB_SCHEMA 환경변수가 없거나 형식이 올바르지 않음")
    return schema


def run_migrations_online() -> None:
    """DB에 연결해 마이그레이션을 실행함. 스키마가 없으면 만들고 search_path를 맞춤."""
    schema = _schema()
    engine = create_engine(_database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        if not _schema_exists(connection, schema):
            connection.execute(text(f"CREATE SCHEMA {schema}"))
        connection.execute(text(f"SET search_path TO {schema}"))
        connection.commit()
        context.configure(connection=connection, target_metadata=None, version_table_schema=schema)
        with context.begin_transaction():
            context.run_migrations()


def _schema_exists(connection: Connection, schema: str) -> bool:
    """스키마가 이미 있는지 확인함. 있으면 만들기 권한이 없는 계정도 실행할 수 있음."""
    row = connection.execute(
        text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :name"), {"name": schema}
    ).first()
    return row is not None


run_migrations_online()
