import pytest
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer

from alembic import command
from tests.conftest import POSTGRES_IMAGE


@pytest.mark.integration
def test_migrations_match_models(database_url: str):
    """Fails when a model changes without a migration (alembic check)"""
    alembic_config = Config("alembic.ini")
    alembic_config.set_main_option("sqlalchemy.url", database_url)
    alembic_config.attributes["configure_logger"] = False

    command.check(alembic_config)


@pytest.mark.integration
def test_migrations_downgrade_and_upgrade_again():
    """Every migration's downgrade works, on a database of its own"""
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as postgres:
        alembic_config = Config("alembic.ini")
        alembic_config.set_main_option("sqlalchemy.url", postgres.get_connection_url())
        alembic_config.attributes["configure_logger"] = False

        command.upgrade(alembic_config, "head")
        command.downgrade(alembic_config, "base")
        command.upgrade(alembic_config, "head")
        command.check(alembic_config)
