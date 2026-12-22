"""
Create or update the database schema.

Kept for the old command (python -m db.create_tables); it now runs the
Alembic migrations, which are the single source of the schema:

    alembic upgrade head

A database created before Alembic (tables already present, no
alembic_version table) needs `alembic stamp 0001` once first.
"""

from alembic import command
from alembic.config import Config


def create_tables():
    command.upgrade(Config("alembic.ini"), "head")


if __name__ == "__main__":
    create_tables()
    print("Database schema is up to date.")
