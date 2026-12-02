from logging.config import fileConfig

from alembic import context

from backend.app.core.config import get_settings
from backend.app.db.base import Base
from backend.app.db.session import engine

# Register all SQLAlchemy models
import backend.app.models


config = context.config
settings = get_settings()


# Configure Alembic logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Metadata containing all registered database tables
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generate migration SQL without a live connection."""

    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Execute migrations using a live database connection."""

    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()