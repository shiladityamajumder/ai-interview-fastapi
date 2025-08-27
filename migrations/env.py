# migrations/env.py
import sys
import os

# Ensure app modules are importable
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

from core.config import settings
from core.database import Base
import models  # noqa
from models.user import VerificationToken

# ------------------------------------------------
# Alembic Config
# ------------------------------------------------
config = context.config

# Enable logging from Alembic .ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ------------------------------------------------
# Normalize DATABASE_URL for Alembic
# ------------------------------------------------
db_url = settings.DATABASE_URL
if db_url.startswith("postgresql+asyncpg"):
    db_url = db_url.replace("postgresql+asyncpg", "postgresql+psycopg2")

config.set_main_option("sqlalchemy.url", db_url)

# ------------------------------------------------
# Configure SQLAlchemy engine for migrations
# ------------------------------------------------
connectable = engine_from_config(
    config.get_section(config.config_ini_section),
    prefix="sqlalchemy.",
    poolclass=pool.NullPool,  # disable pooling for migrations
)

# ------------------------------------------------
# Metadata for autogeneration
# ------------------------------------------------
target_metadata = Base.metadata

# ------------------------------------------------
# Offline migration (no DB connection)
# ------------------------------------------------
def run_migrations_offline():
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

# ------------------------------------------------
# Online migration (with DB connection)
# ------------------------------------------------
def run_migrations_online():
    """Run migrations in 'online' mode."""
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()

# ------------------------------------------------
# Entry point
# ------------------------------------------------
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()