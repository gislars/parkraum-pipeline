import os

import pytest

from parkraum.database import connect


def pytest_collection_modifyitems(items):
    # Die Tests löschen Schemas. Ohne die Freigabe aus compose.test.yaml laufen sie nie.
    for item in items:
        if {"integration", "reference"} & set(item.path.parts):
            item.add_marker(pytest.mark.integration)
            if os.environ.get("PARKRAUM_TEST_DB") != "1":
                item.add_marker(pytest.mark.skip(reason="nur über `make test`"))


@pytest.fixture
def conn():
    with connect() as connection:
        connection.execute(
            "drop schema if exists osm, build, core, api, legacy, processing, meta cascade"
        )
        yield connection
