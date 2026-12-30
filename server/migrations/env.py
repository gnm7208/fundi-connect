"""Alembic environment: reads the same models and database address as the app."""

from alembic import context
from sqlalchemy import create_engine, pool

import server.models  # noqa: F401  registers every table on db.metadata
from server.config import Config
from server.extensions import db


def run(connection):
    context.configure(
        connection=connection,
        target_metadata=db.metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


# `flask init-db` passes its own connection. The alembic command line has none.
given = context.config.attributes.get("connection")
if given is not None:
    run(given)
else:
    engine = create_engine(Config.SQLALCHEMY_DATABASE_URI, poolclass=pool.NullPool)
    with engine.connect() as own:
        run(own)
