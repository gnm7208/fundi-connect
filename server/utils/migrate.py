"""Bring the database up to date, whatever state it is in."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from server.extensions import db

ROOT = Path(__file__).resolve().parents[2]

# The tables exactly as db.create_all() made them before migrations existed.
BASELINE = "0001"


def migrate_database():
    """Run every migration the database has not had yet, and return its new revision.

    Databases made before migrations existed hold the tables but no record of a revision.
    Those are marked as being at the baseline first, so nothing is created twice.
    """
    config = Config(str(ROOT / "alembic.ini"))
    with db.engine.begin() as connection:
        config.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        if "users" in tables and "alembic_version" not in tables:
            command.stamp(config, BASELINE)
        command.upgrade(config, "head")
        return MigrationContext.configure(connection).get_current_revision()
