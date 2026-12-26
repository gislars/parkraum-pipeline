import os
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import count
from threading import Thread

import pytest

from parkraum import cli, pipeline, regions, tools
from parkraum.config import load_parameters
from parkraum.database import connect
from tests.conftest import reset
from tests.integration.osm import OsmFile, write_together

NETWORK = pytest.StashKey[int]()
IDS = 10_000  # je Netz


class Built(Exception):
    """Das Netz eines Tests steht, gerechnet wird später gemeinsam."""


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    """Tests, die nur ein Netz bauen und abfragen, teilen sich einen einzigen Import.

    Ihre Netze liegen weit auseinander, und jeder Test sieht nur sein eigenes. Wer mehr braucht,
    etwa die Kommandozeile oder einen zweiten Import, rechnet allein: automatisch durch weitere
    Fixtures oder mit der Markierung `own_import`.
    """
    number = count()
    for item in items:
        parameters = item.callspec.params.keys() if hasattr(item, "callspec") else set()
        uses = set(item._fixtureinfo.argnames) - parameters
        if uses == {"osm", "run"} and not item.get_closest_marker("own_import"):
            item.stash[NETWORK] = next(number)
            item.add_marker(pytest.mark.xdist_group("shared"))
    # Zusammenhängend, denn die übrigen Tests räumen die Datenbank auf.
    items.sort(key=lambda item: NETWORK not in item.stash)


def network(item):
    """Eigener Platz und eigene OSM-IDs für jedes Netz."""
    number = item.stash.get(NETWORK, None)
    if number is None:
        return OsmFile()
    column, row = divmod(number, 50)  # mehr Zeilen passen nicht in die Region
    return OsmFile(column * 2000, (row - 25) * 2000, first_id=number * IDS + 1)


@pytest.fixture
def osm(request):
    return network(request.node)


@pytest.fixture
def run(request, osm, tmp_path):
    """Funktion, die die gebaute OSM-Datei importiert, rechnet und eine Abfrage liefert."""
    if NETWORK in request.node.stash:
        with connect() as connection:
            yield partial(shared_result, connection, request.node, tmp_path)
        return
    conn = request.getfixturevalue("conn")

    def execute():
        calculate(conn, osm.write(tmp_path / "test.osm"))
        return lambda sql: conn.execute(sql).fetchall()

    yield execute


def calculate(conn, source):
    tools.import_osm(conn, source)
    if not regions.listing(conn):
        regions.add_bbox(conn, "test", "13,52,16,53")
    result = pipeline.process(conn, load_parameters())
    assert result.failures == {}


def shared_result(conn, item, directory):
    """Rechnet beim ersten Test alle Netze und zeigt jedem Test nur seines."""
    # Der Vermerk verschwindet mit dem Schema, sobald ein anderer Test aufräumt.
    known = conn.execute("select obj_description(to_regnamespace('osm'))").fetchone()
    if known != ("shared",):
        reset(conn)
        members = [other for other in item.session.items if NETWORK in other.stash]
        calculate(conn, write_together(map(build, members), directory / "shared.osm"))
        pipeline.refresh_statistics(conn, load_parameters())
        conn.execute("comment on schema osm is 'shared'")
    own = network(item)
    here = f"st_setsrid(st_point({own.longitude}, {own.latitude}), 4326)::geography"

    def only_own(table):
        if table[0] == "api.tag_issue":  # hat keine Geometrie
            place = f"osm_id between {own.first_id} and {own.first_id + IDS - 1}"
        else:
            place = f"st_dwithin(st_transform(geom, 4326)::geography, {here}, 1000)"
        return f"(select * from {table[0]} where {place})"

    def query(sql):
        # Aus `api.segment` wird der Ausschnitt mit dem Netz dieses Tests.
        return conn.execute(re.sub(r"\b(?:api|core|osm|processing)\.\w+", only_own, sql)).fetchall()

    return query


def build(item):
    """Führt den Test bis zum Aufruf von `run` aus und liefert sein Netz."""

    def stop():
        raise Built

    osm = network(item)
    parameters = item.callspec.params if hasattr(item, "callspec") else {}
    with pytest.raises(Built):
        item.function(**parameters, osm=osm, run=stop)
    return osm


TEMPLATES = set()


@pytest.fixture
def prepared(monkeypatch, tmp_path):
    """Verbindung zu einer frischen Kopie eines fertig gerechneten Netzes.

    Importiert und gerechnet wird je Name und Prozess nur einmal, das Kopieren dauert viel kürzer.
    """
    base = os.environ["PGDATABASE"]
    connections = []

    def copy(name, build):
        template, own = f"{base}_{name}", f"{base}_copy"
        with connect() as admin:
            if template not in TEMPLATES:
                admin.execute(f"drop database if exists {template} with (force)")
                admin.execute(f"create database {template}")
                monkeypatch.setenv("PGDATABASE", template)
                osm = OsmFile()
                build(osm)
                with connect() as connection:
                    calculate(connection, osm.write(tmp_path / f"{name}.osm"))
                    pipeline.refresh_statistics(connection, load_parameters())
                TEMPLATES.add(template)
            admin.execute(f"drop database if exists {own} with (force)")
            admin.execute(f"create database {own} template {template}")
        monkeypatch.setenv("PGDATABASE", own)
        connections.append(connect())
        return connections[-1]

    yield copy
    for connection in connections:
        connection.close()


def build_street(osm):
    osm.way((0, 0), (100, 0), parking__both="lane")


@pytest.fixture
def one_street(prepared):
    """Datenbank mit einer Straße von 100 m, auf beiden Seiten wird geparkt."""
    return prepared("street", build_street)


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
    Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield DiffServer(directory, f"http://127.0.0.1:{server.server_port}")
    server.shutdown()


@pytest.fixture
def versions(monkeypatch, tmp_path):
    """Liefert die aktuelle Kennung jeder Kachel, dazu die für alle unter dem Schlüssel None."""
    monkeypatch.setenv("TILE_VERSION_DIR", str(tmp_path / "web"))
    monkeypatch.delenv("TILE_CATALOG_URL", raising=False)
    root = tmp_path / "web" / ".tile-version"

    def read():
        base = root / (root / "current").readlink()
        found = {
            tuple(map(int, path.relative_to(base).parts)): str(path.readlink())
            for path in base.glob("*/*/*")
        }
        statistics = base / "statistics"
        return {
            **found,
            None: base.name,
            "statistics": str(statistics.readlink()) if statistics.is_symlink() else None,
        }

    return read
