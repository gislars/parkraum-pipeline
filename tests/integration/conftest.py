import os

import pytest

from parkraum import pipeline, tools
from parkraum.config import load_parameters
from tests.integration.osm import OsmFile


def pytest_collection_modifyitems(items):
    # Die Tests löschen Schemas. Ohne die Freigabe aus compose.test.yaml laufen sie nie.
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)
            if os.environ.get("PARKRAUM_TEST_DB") != "1":
                item.add_marker(pytest.mark.skip(reason="nur über `make test`"))


@pytest.fixture
def conn():
    with pipeline.connect() as connection:
        connection.execute("drop schema if exists osm, build, core, api, legacy, meta cascade")
        yield connection


@pytest.fixture
def osm():
    return OsmFile()


@pytest.fixture
def run(conn, osm, tmp_path):
    """Funktion, die die gebaute OSM-Datei importiert, rechnet und eine Abfrage liefert."""

    def execute():
        tools.import_osm(conn, osm.write(tmp_path / "test.osm"))
        pipeline.process(conn, load_parameters(), lambda stage, seconds: None)
        return lambda sql: conn.execute(sql).fetchall()

    return execute
