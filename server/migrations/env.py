import os

from alembic import context
from sqlalchemy import engine_from_config, pool

config = context.config


def sync_database_url(url: str) -> str:
    """Alembic uses a synchronous engine; application requests retain asyncpg."""
    return url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)


database_url = os.environ.get("DATABASE_URL")
if database_url:
    config.set_main_option("sqlalchemy.url", sync_database_url(database_url))


def run_migrations_online() -> None:
    connectable = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
