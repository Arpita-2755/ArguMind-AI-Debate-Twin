from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from config.database import DATABASE_URL
from db.base import Base

# Import every model so autogenerate and `alembic check` see them.
import db.models.reasoning_memory  # noqa: F401
import db.models.evidence_chunk  # noqa: F401
import db.models.user  # noqa: F401
import db.models.debate  # noqa: F401


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:

    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:

    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured.")

    engine = create_engine(DATABASE_URL, poolclass=pool.NullPool)

    with engine.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
