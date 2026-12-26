"""Verlauf der Erfassung aus der OSM-Historie und aus dem laufenden Bestand (ADR 0027)."""

import json
import subprocess
from xml.etree import ElementTree as ET

import pytest

from parkraum import cli, history
from parkraum.config import load_parameters
from tests.integration.osm import LAT, LON, METERS_PER_DEGREE_LAT, METERS_PER_DEGREE_LON, TIMESTAMP

ROAD = {"highway": "residential"}
OLD = {**ROAD, "parking:lane:both": "parallel"}
NEW = {**ROAD, "parking:both": "lane"}
LAST_EDIT = "2023-03-20T08:00:00Z"
TODAY = TIMESTAMP[:10]  # Datenstand des Bestands


class HistoryFile:
    """Alle Fassungen von Punkten und Straßen, mit Nutzerdaten wie bei Geofabrik."""

    def __init__(self):
        self._objects = {}

    def _add(self, kind, number, timestamp, visible, **attributes):
        versions = self._objects.setdefault((kind, number), [])
        element = ET.Element(
            kind,
            id=str(number),
            version=str(len(versions) + 1),
            timestamp=timestamp,
            visible=str(visible).lower(),
            changeset="1",
            uid="77",
            user="geheimer-name",
            **attributes,
        )
        versions.append(element)
        return element

    def node(self, number, timestamp, x, y):
        lon, lat = LON + x / METERS_PER_DEGREE_LON, LAT + y / METERS_PER_DEGREE_LAT
        self._add("node", number, timestamp, True, lon=f"{lon:.7f}", lat=f"{lat:.7f}")

    def way(self, number, timestamp, refs, tags):
        way = self._add("way", number, timestamp, bool(refs))
        for ref in refs:
            ET.SubElement(way, "nd", ref=str(ref))
        for key, value in tags.items():
            ET.SubElement(way, "tag", k=key, v=value)

    def road(self, number, y, *versions):
        """Straße von x = -50 bis 50, je Fassung Zeitpunkt und Tags (None = gelöscht)."""
        refs = (number * 10, number * 10 + 1)
        for ref, x in zip(refs, (-50, 50), strict=True):
            self.node(ref, "2015-01-01T00:00:00Z", x, y)
        for timestamp, tags in versions:
            self.way(number, timestamp, refs if tags else (), tags or {})

    def write(self, path):
        root = ET.Element("osm", version="0.6")
        for _, versions in sorted(self._objects.items()):
            root.extend(versions)
        # Nur PBF vermerkt, dass eine Datei Historie enthält.
        text = path.with_suffix("").with_suffix(".osh")
        ET.ElementTree(root).write(text, encoding="utf-8", xml_declaration=True)
        subprocess.run(["osmium", "cat", text, "-o", path, "--overwrite"], check=True)
        return path


@pytest.fixture
def past(tmp_path):
    file = HistoryFile()
    # Legt fest, bis wann die Datei reicht.
    file.road(900, 9000, (LAST_EDIT, ROAD))
    return file


def build_town(osm):
    osm.boundary("Stadt", (-300, -300), (300, -300), (300, 300), (-300, 300), admin_level="8")
    osm.way((-50, 0), (50, 0), parking__left="lane", parking__lane__right="parallel")


@pytest.fixture
def town_conn(prepared):
    """Heutiger Bestand: eine Stadt mit einer Straße, eine Seite neu, eine alt erfasst."""
    return prepared("town", build_town)


@pytest.fixture
def town(town_conn):
    return lambda sql: town_conn.execute(sql).fetchall()


@pytest.fixture
def read(town, past, tmp_path, command):
    """Liest die Historie ein und liefert erfasste Kilometer je Tag."""

    def execute(*arguments):
        code, output = command("history", past.write(tmp_path / "past.osh.pbf"), *arguments)
        assert code == 0, output
        rows = town(
            "select day::text, none_km, old_km, new_km from meta.history"
            " where place_id like 'relation/%' and day < '2024-01-01' order by day"
        )
        return {day: tuple(round(float(value), 2) for value in values) for day, *values in rows}

    return execute


def test_old_and_new_tags_are_told_apart(past, read):
    past.road(
        1,
        0,
        ("2015-01-01T00:00:00Z", ROAD),
        ("2021-02-10T00:00:00Z", OLD),
        ("2022-12-31T23:59:59Z", NEW),
    )
    months = read()

    assert (min(months), max(months)) == ("2021-01-01", "2023-03-01")
    assert len(months) == 27
    assert months["2021-01-01"] == months["2021-02-01"] == (0.2, 0, 0)
    assert months["2021-03-01"] == months["2022-12-01"] == (0, 0.2, 0)
    assert months["2023-01-01"] == months["2023-03-01"] == (0, 0, 0.2)


def test_each_side_counts_and_new_tags_win(past, read):
    tags = {**ROAD, "parking:left": "no", "parking:lane:both": "parallel"}
    past.road(1, 0, ("2015-01-01T00:00:00Z", tags))

    assert read()["2021-01-01"] == (0, 0.1, 0.1)


def test_deleted_and_rededicated_roads_end(past, read):
    past.road(1, 0, ("2015-01-01T00:00:00Z", ROAD), ("2021-05-01T00:00:00Z", None))
    past.road(2, 50, ("2015-01-01T00:00:00Z", NEW), ("2021-08-01T00:00:00Z", {"highway": "path"}))
    months = read()

    assert months["2021-04-01"] == (0.2, 0, 0.2)
    # Eine Änderung genau um Mitternacht gilt an diesem Tag schon.
    assert months["2021-05-01"] == months["2021-07-01"] == (0, 0, 0.2)
    assert months["2021-08-01"] == (0, 0, 0)


def test_only_roads_that_matter_count(past, read):
    past.road(1, 0, ("2015-01-01T00:00:00Z", {"highway": "service"}))
    past.road(2, 50, ("2015-01-01T00:00:00Z", {**NEW, "highway": "service"}))
    past.road(3, 90, ("2015-01-01T00:00:00Z", {"highway": "pedestrian"}))
    past.road(4, 120, ("2015-01-01T00:00:00Z", {**NEW, "highway": "construction"}))
    past.road(5, 2000, ("2015-01-01T00:00:00Z", NEW))  # außerhalb der Stadt

    assert read()["2021-01-01"] == (0, 0, 0.2)


def test_sides_belong_to_the_area_they_lie_in(osm, run, command, past, tmp_path):
    """Grenzen verlaufen oft genau auf einer Straße."""
    osm.boundary("Nord", (-300, 0), (300, 0), (300, 300), (-300, 300), admin_level="10")
    osm.boundary("Süd", (-300, -300), (300, -300), (300, 0), (-300, 0), admin_level="10")
    osm.way((-50, 0), (50, 0), parking__left="lane")
    query = run()
    past.road(1, 0, ("2015-01-01T00:00:00Z", {**ROAD, "parking:left": "lane"}))
    assert command("history", past.write(tmp_path / "past.osh.pbf"))[0] == 0

    for day in ("2021-01-01", TODAY):
        rows = query(
            "select s.name, round(h.none_km, 2)::float, round(h.new_km, 2)::float"
            " from meta.history as h inner join core.statistics as s on h.place_id = s.id"
            f" where s.admin_level = '10' and h.day = '{day}' order by s.name"
        )
        assert rows == [("Nord", 0, 0.1), ("Süd", 0.1, 0)]


def test_moved_nodes_change_the_length(past, read):
    past.road(1, 0, ("2015-01-01T00:00:00Z", ROAD), ("2022-01-01T00:00:00Z", NEW))
    past.node(11, "2021-12-31T00:00:00Z", 150, 0)

    months = read()
    assert months["2022-02-01"] == (0, 0, 0.4)


def test_present_state_is_added_and_matches_statistics(town, read):
    read()
    ((none, old, new),) = town(
        "select none_km::float, old_km::float, new_km::float from meta.history"
        " where place_id like 'relation/%' order by day desc limit 1"
    )
    ((kerb, recorded),) = town(
        "select kerb_km, kerb_recorded_km from api.statistics where name = 'Stadt'"
    )
    assert (none, old) == pytest.approx((0, 0.1), abs=0.001)
    assert new == pytest.approx(float(recorded), rel=0.01)
    assert none + old + new == pytest.approx(float(kerb), rel=0.01)


def test_reading_again_changes_nothing(past, town, read):
    past.road(1, 0, ("2015-01-01T00:00:00Z", ROAD), ("2022-06-05T00:00:00Z", NEW))
    everything = "select * from meta.history order by place_id, day"
    read()
    first = town(everything)
    read("--region", "test")

    assert town(everything) == first


def test_past_may_be_read_after_the_present_was_recorded(town, town_conn, past, read):
    history.record(town_conn, load_parameters().history)
    past.road(1, 0, ("2015-01-01T00:00:00Z", ROAD))
    read()

    ((days, today),) = town(
        "select count(*), max(day)::text from meta.history where place_id like 'relation/%'"
    )
    assert (days, today) == (28, TODAY)


def test_one_value_per_month_and_the_latest_remain(town, town_conn):
    town_conn.execute(
        "insert into meta.history select id, day, 1, 0, 0 from core.statistics,"
        " unnest(array['2025-12-01'::date, '2025-12-10']) as day"
    )
    history.record(town_conn, load_parameters().history)
    history.record(town_conn, load_parameters().history)

    rows = town("select day::text from meta.history where place_id = 'region/test' order by day")
    assert rows == [("2025-12-01",), (TODAY,)]


def test_no_personal_data_and_no_leftovers(town, past, tmp_path, command, monkeypatch):
    monkeypatch.chdir(tmp_path)
    seen = []
    original = history._lines

    def spy(*arguments, **options):
        for line in original(*arguments, **options):
            seen.append(line)
            yield line

    monkeypatch.setattr(history, "_lines", spy)
    past.road(1, 0, ("2015-01-01T00:00:00Z", NEW))
    assert command("history", past.write(tmp_path / "past.osh.pbf"))[0] == 0
    assert seen
    assert not any("geheimer" in line for line in seen)
    assert list(tmp_path.rglob(".history-*")) == []


def test_file_for_the_website(town, past, tmp_path, command):
    past.road(1, 0, ("2015-01-01T00:00:00Z", ROAD), ("2022-06-05T00:00:00Z", OLD))
    command("history", past.write(tmp_path / "past.osh.pbf"))
    assert command("downloads", tmp_path / "downloads")[0] == 0

    data = json.loads((tmp_path / "downloads/test/history.json").read_text(encoding="utf-8"))
    region, city = data["areas"]
    assert (region["id"], city["name"]) == ("region/test", "Stadt")
    assert len(data["days"]) == len(city["old"]) == len(city["new"]) == 28
    assert city["old"][:2] == [0, 0]
    assert city["old"][18] == 100
    assert data["begin"] == "2022-01-01"
    assert "OpenStreetMap" in data["attribution"]


def test_errors_are_explained(town, past, tmp_path, command):
    code, output = command("history", tmp_path / "fehlt.osh.pbf")
    assert (code, "nicht gefunden" in output) == (1, True)

    code, output = command("history", past.write(tmp_path / "past.osh.pbf"), "--region", "nirgends")
    assert (code, "gibt es nicht" in output) == (1, True)

    plain = tmp_path / "plain.osm"
    plain.write_text('<osm version="0.6"/>', encoding="utf-8")
    code, output = command("history", plain)
    assert (code, "keine OSM-Historie" in output) == (1, True)

    code, output = command("history-save", tmp_path / "history.csv")
    assert (code, "noch keinen Verlauf" in output) == (1, True)


def test_saved_history_restores_everything(town_conn, past, read, command, tmp_path):
    past.road(1, 0, ("2015-01-01T00:00:00Z", OLD), ("2022-06-05T00:00:00Z", NEW))
    read()
    everything = "select * from meta.history order by place_id, day"
    before = town_conn.execute(everything).fetchall()
    target = tmp_path / "folder/history.csv"
    code, output = command("history-save", target)
    assert (code, f"{len(before)} Werte" in output) == (0, True)

    town_conn.execute("truncate meta.history")
    assert command("history-load", target)[0] == 0
    assert command("history-load", target)[0] == 0
    assert town_conn.execute(everything).fetchall() == before


def test_saving_does_not_wait_for_a_running_calculation(town_conn, command, tmp_path, monkeypatch):
    town_conn.execute(
        "insert into meta.history (place_id, day, none_km, old_km, new_km)"
        " values ('test', '2020-01-01', 1, 0, 0)"
    )
    monkeypatch.setenv("PGOPTIONS", "-c statement_timeout=2s")
    with town_conn.transaction():
        # Diese Sperren hält ein Stapel, während er rechnet und veröffentlicht.
        town_conn.execute("lock table meta.cell, meta.run in row exclusive mode")
        code, output = command("history-save", tmp_path / "history.csv")
    assert (code, "1 Werte in" in output) == (0, True)


def test_saving_leaves_an_empty_database_untouched(conn, command, tmp_path):
    code, output = command("history-save", tmp_path / "history.csv")
    assert (code, "noch keinen Verlauf" in output) == (1, True)
    assert conn.execute("select to_regnamespace('meta')").fetchone() == (None,)


def test_loading_keeps_newer_values_of_the_server(town, town_conn, command, tmp_path):
    history.record(town_conn, load_parameters().history)
    ((before,),) = town(
        f"select new_km from meta.history where place_id = 'region/test' and day = '{TODAY}'"
    )
    source = tmp_path / "history.csv"
    source.write_text(
        "place_id,day,none_km,old_km,new_km\nregion/test,2025-11-01,3,2,1\nregion/test,2025-12-01,1,2,3\n",
        encoding="utf-8",
    )
    assert command("history-load", source)[0] == 0

    rows = town(
        "select day::text, new_km from meta.history where place_id = 'region/test' order by day"
    )
    assert rows == [("2025-11-01", 1), ("2025-12-01", 3), (TODAY, before)]


def test_broken_files_change_nothing(town, town_conn, command, tmp_path):
    header = "place_id,day,none_km,old_km,new_km\n"
    cases = [
        (None, "keine lesbare CSV"),
        ("", "keine lesbare CSV"),
        ("a,b\n1,2\n", "braucht die Spalten"),
        (f"{header}x,gestern,1,1,1\n", "ungültige Werte"),
        (f"{header}x,2021-01-01,1\n", "ungültige Werte"),
        (header + "x,2021-01-01,1,1,1\n" * 2, "ungültige Werte"),
    ]
    history.record(town_conn, load_parameters().history)
    before = town("select * from meta.history order by place_id, day")
    source = tmp_path / "history.csv"
    for content, message in cases:
        if content is not None:
            source.write_text(content, encoding="utf-8")
        code, output = command("history-load", source)
        assert (code, message in " ".join(output.split())) == (1, True), (content, output)
        assert town("select * from meta.history order by place_id, day") == before, content


def test_removed_region_loses_its_history(town, town_conn, command):
    history.record(town_conn, load_parameters().history)
    assert town("select count(*) from meta.history where place_id = 'region/test'") == [(1,)]
    assert command("region", "remove", "test")[0] == 0
    assert town("select count(*) from meta.history where place_id = 'region/test'") == [(0,)]


def test_follow_records_with_the_downloads(town, town_conn, monkeypatch, tmp_path):
    cli._write_downloads(town_conn, load_parameters(), tmp_path / "downloads", "http://x", 1)

    assert town("select count(*) from meta.history where day = '2026-01-01'") == [(2,)]
    assert (tmp_path / "downloads/test/history.json").exists()
