"""Alembic environment for MedGuard AI.

SCAFFOLD ONLY: this file wires Alembic to ``DATABASE_URL`` and the existing
SQLAlchemy metadata. It does not autogenerate or apply any migration by
itself. Review each revision before running ``alembic upgrade``.
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from models.db_models import Base  # existing ORM metadata (do not edit here)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Environment always wins over the placeholder in alembic.ini.
database_url = os.getenv("DATABASE_URL")
if database_url:
    config.set_main_option("sqlalchemy.url", database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit SQL without connecting (safe for review)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect using DATABASE_URL and run reviewed revisions."""
    connectable = create_engine(
        config.get_main_option("sqlalchemy.url"),
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
