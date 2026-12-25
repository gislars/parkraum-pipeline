import os

import pytest

from parkraum.database import connect


def pytest_configure(config):
    """Bei parallelen Tests bekommt jeder Prozess eine eigene Datenbank."""
    if os.environ.get("PARKRAUM_TEST_DB") != "1":
        return
    if hasattr(config, "workerinput"):
        name = f"test_{config.workerinput['workerid']}"
        with connect() as connection:
            connection.execute(f"drop database if exists {name}")
            connection.execute(f"create database {name}")
        os.environ["PGDATABASE"] = name
    else:
        # Rollen gelten für den ganzen Server, die Prozesse kämen sich beim Anlegen in die Quere.
        with connect() as connection:
            role = "select 1 from pg_roles where rolname = 'parkraum_reader'"
            if connection.execute(role).fetchone() is None:
                connection.execute("create role parkraum_reader nologin")


def pytest_collection_modifyitems(items):
    # Die Tests löschen Schemas. Ohne die Freigabe aus compose.test.yaml laufen sie nie.
    for item in items:
        if {"integration", "reference"} & set(item.path.parts):
            item.add_marker(pytest.mark.integration)
            if os.environ.get("PARKRAUM_TEST_DB") != "1":
                item.add_marker(pytest.mark.skip(reason="nur über `make test`"))


def reset(connection):
    connection.execute(
        "drop schema if exists osm, build, core, api, legacy, processing, meta cascade"
    )


@pytest.fixture
def conn():
    with connect() as connection:
        reset(connection)
        yield connection
