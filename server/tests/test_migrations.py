"""The migrations must build the same tables as the models, on new and old databases."""

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask import Flask
from sqlalchemy import inspect

from server.extensions import db
from server.models.user import User
from server.utils.migrate import migrate_database


@pytest.fixture
def app_context(tmp_path):
    """Use a throwaway database file, in place of the shared in-memory one."""
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{tmp_path}/test.db"
    db.init_app(app)
    with app.app_context():
        yield
        db.session.remove()
        db.engine.dispose()


def differences():
    with db.engine.connect() as connection:
        return compare_metadata(MigrationContext.configure(connection), db.metadata)


def test_an_empty_database_gets_every_table_the_models_need():
    migrate_database()

    assert set(db.metadata.tables) <= set(inspect(db.engine).get_table_names())
    # If this fails, a model changed without a migration to go with it.
    assert differences() == []


def test_a_database_from_before_migrations_keeps_its_people():
    db.create_all()
    db.session.add(
        User(
            email="amina@example.com",
            phone="+254700000001",
            password_hash="x",
            role="customer",
            full_name="Amina",
        )
    )
    db.session.commit()

    migrate_database()

    assert User.query.one().full_name == "Amina"
    assert differences() == []


def test_running_it_on_every_deploy_changes_nothing():
    first = migrate_database()

    assert first
    assert migrate_database() == first
