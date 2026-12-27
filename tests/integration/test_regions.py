"""Regionen hinzufügen, überlappen und entfernen."""

import json

import pytest

from tests.integration.osm import LAT, LON, METERS_PER_DEGREE_LAT, METERS_PER_DEGREE_LON


def degrees(x, y):
    return [LON + x / METERS_PER_DEGREE_LON, LAT + y / METERS_PER_DEGREE_LAT]


def box(west, east):
    return ",".join(str(value) for value in (*degrees(west, -500), *degrees(east, 500)))


@pytest.fixture
def town(osm, command, tmp_path):
    for x in (0, 4000, 8000):
        osm.way((x, 0), (x + 100, 0), parking__both="lane")
    osm.boundary("Teststadt", (3000, -500), (5000, -500), (5000, 500), (3000, 500))
    assert command("import", osm.write(tmp_path / "stadt.osm"))[0] == 0
    return osm


def positions(conn):
    rows = conn.execute("select distinct way_id from api.segment order by 1").fetchall()
    return len(rows)


def test_regions_are_added_and_removed_without_import(conn, town, command, tmp_path):
    assert command("region", "add", "west", "--bbox", box(-500, 500))[0] == 0
    command("process")
    assert positions(conn) == 1

    found = command("region", "search", "teststadt")[1]
    relation = found.split()[0]
    assert "Teststadt" in found
    assert "1 neue Kacheln" in command("region", "add", "stadt", "--relation", relation)[1]
    listing = command("region", "list")[1]
    assert "Region stadt" in listing
    assert "1 Kacheln warten" in listing
    assert "Lauf 2: 1 Kacheln" in command("process")[1]
    assert positions(conn) == 2

    # Überlappend: Die schon berechnete Kachel wird nicht noch einmal gerechnet.
    ring = [degrees(*point) for point in ((3000, -400), (9000, -400), (9000, 400), (3000, 400))]
    feature = {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[*ring, ring[0]]]},
    }
    path = tmp_path / "ost.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}))
    assert "1 neue Kacheln" in command("region", "add", "ost", "--geojson", path)[1]
    command("process")
    assert positions(conn) == 3

    command("region", "remove", "stadt")
    assert positions(conn) == 3
    command("region", "remove", "ost")
    assert positions(conn) == 1
    assert conn.execute("select count(*) from meta.cell").fetchone() == (1,)


def test_removed_region_leaves_nothing_behind(conn, town, command, tmp_path):
    town.area(8020, 5, 30, 2)
    command("import", town.write(tmp_path / "flaeche.osm"))
    command("region", "add", "west", "--bbox", box(-500, 500))
    command("region", "add", "ost", "--bbox", box(7500, 8500))
    command("process")
    assert conn.execute("select count(*) from core.parking_area").fetchone() == (1,)

    command("region", "remove", "ost")

    # Alle Ergebnistabellen je Kachel, auch künftige.
    tables = conn.execute(
        "select c.table_name from information_schema.columns as c"
        " inner join information_schema.tables as t using (table_schema, table_name)"
        " where c.table_schema = 'core' and c.column_name = 'cell_x'"
        " and t.table_type = 'BASE TABLE'"
    ).fetchall()
    assert ("parking_area",) in tables
    for (table,) in tables:
        left = conn.execute(
            f"select count(*) from core.{table} as t where not exists ("
            " select 1 from meta.cell as c where c.x = t.cell_x and c.y = t.cell_y)"
        ).fetchone()
        assert left == (0,), table


def test_export_of_one_region(town, command, tmp_path):
    command("region", "add", "west", "--bbox", box(-500, 500))
    command("region", "add", "alles", "--bbox", box(-500, 9000))
    command("process")
    target = tmp_path / "ausgabe"
    code, _ = command("export", target, "--format", "geojson", "--region", "west")
    assert code == 0
    assert len(json.loads((target / "west" / "segment_west.geojson").read_text())["features"]) == 2
    assert "gibt es nicht" in command("export", target, "--region", "fehlt")[1]


def test_new_import_recalculates_all_regions(conn, town, command, tmp_path):
    command("region", "add", "alles", "--bbox", box(-500, 9000))
    command("process")
    town.way((6000, 0), (6100, 0), parking__both="lane")
    command("import", town.write(tmp_path / "neu.osm"))
    assert positions(conn) == 3
    assert "4 Kacheln" in command("process")[1]
    assert positions(conn) == 4


def test_each_cell_uses_its_utm_zone(conn, osm, command, tmp_path):
    """In EPSG:25833 wären 1.000 m bei 7° Ost rund 5 m zu lang."""
    offset = -8 * METERS_PER_DEGREE_LON
    osm.way((offset, 0), (offset + 1000, 0), parking__left="lane")
    osm.way((0, 0), (1000, 0), parking__left="lane")
    command("import", osm.write(tmp_path / "zonen.osm"))
    command("region", "add", "alles", "--bbox", "6,52,16,53")
    command("process")
    west, east = conn.execute(
        "select length_m / st_length(geom::geography) from api.segment order by way_id"
    ).fetchall()
    assert west[0] == pytest.approx(0.9997, abs=0.0004)
    assert east[0] == pytest.approx(0.9996, abs=0.0004)


def test_invalid_regions_name_the_problem(town, command):
    for arguments, message in (
        (["Größe", "--bbox", "1,1,2,2"], "a-z, 0-9"),
        (["test"], "genau eine Grenze"),
        (["test", "--bbox", "1,2"], "West,Süd,Ost,Nord"),
        (["test", "--bbox", "1,1,1,1"], "keine Fläche"),
        (["test", "--relation", "999"], "Relation 999"),
        (["test", "--geojson", "fehlt.geojson"], "keine lesbare GeoJSON"),
    ):
        code, output = command("region", "add", *arguments)
        assert (code, message in output) == (1, True), output
    command("region", "add", "west", "--bbox", box(-500, 500))
    assert "gibt es schon" in command("region", "add", "west", "--bbox", box(0, 9))[1]
    assert "gibt es nicht" in command("region", "remove", "ost")[1]
    assert "Nichts gefunden" in command("region", "search", "Atlantis")[1]


def test_region_needs_an_import(conn, command):
    assert "Zuerst `parkraum import`" in command("region", "add", "x", "--bbox", "1,1,2,2")[1]
    assert "Zuerst `parkraum import`" in command("region", "search", "x")[1]
