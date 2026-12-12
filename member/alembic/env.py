"""Alembic 실행 환경. 접속 정보는 환경변수 DB_DSN, 스키마 이름은 DB_SCHEMA에서 읽음.

앱 코드(app/)는 SQLAlchemy를 쓰지 않으며, 이 파일은 마이그레이션 실행 환경에서만 쓰임(ADR-019).
"""
import os
from logging.config import fileConfig

from sqlalchemy import create_engine, pool

from alembic import context

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

SCHEMA = os.environ["DB_SCHEMA"]  # 버전 기록 테이블도 서비스 스키마 안에 둠(서비스 계정은 public에 만들 수 없음)


def _database_url() -> str:
    """DB_DSN(postgresql://...)을 psycopg 3 드라이버용 URL로 바꿈."""
    dsn = os.environ["DB_DSN"]
    return dsn.replace("postgresql://", "postgresql+psycopg://", 1)


def run_migrations_offline() -> None:
    """DB에 연결하지 않고 SQL 스크립트만 출력함."""
    context.configure(url=_database_url(), literal_binds=True, version_table_schema=SCHEMA,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """DB에 연결해 마이그레이션을 적용함."""
    engine = create_engine(_database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, version_table_schema=SCHEMA)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
