import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from parkraum import cli, pipeline, regions, tools
from parkraum.config import load_parameters
from parkraum.database import connect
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
    with connect() as connection:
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
        if not regions.listing(conn):
            regions.add_bbox(conn, "test", "13,52,16,53")
        result = pipeline.process(conn, load_parameters())
        assert result.failures == {}
        return lambda sql: conn.execute(sql).fetchall()

    return execute


@pytest.fixture
def command(monkeypatch, capsys):
    """Ruft die Kommandozeile auf und liefert Rückgabewert und Ausgabe."""

    def call(*arguments):
        monkeypatch.setattr("sys.argv", ["parkraum", *map(str, arguments)])
        with pytest.raises(SystemExit) as result:
            cli.main()
        output = capsys.readouterr()
        return result.value.code, output.out + output.err

    return call


class DiffServer:
    """Liefert Änderungen im selben Aufbau wie die OSM-Server."""

    def __init__(self, directory, url):
        self.url = url
        self._directory = directory / "000" / "000"
        self._directory.mkdir(parents=True)
        self._root = directory
        self._sequence = 0
        self._write_state("2026-01-01T08:00:00Z")

    def publish(self, osm, before):
        self._sequence += 1
        osm.write_changes(before, self._directory / f"{self._sequence:03}.osc.gz")
        self._write_state(f"2026-01-01T12:{self._sequence:02}:00Z")

    def _write_state(self, timestamp):
        escaped = timestamp.replace(":", "\\:")
        state = f"sequenceNumber={self._sequence}\ntimestamp={escaped}\n"
        (self._directory / f"{self._sequence:03}.state.txt").write_text(state)
        (self._root / "state.txt").write_text(state)


@pytest.fixture
def diff_server(tmp_path):
    directory = tmp_path / "diffs"
    directory.mkdir()
    handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    Thread(target=server.serve_forever, daemon=True).start()
    yield DiffServer(directory, f"http://127.0.0.1:{server.server_port}")
    server.shutdown()
