"""Kennzahlen je Region und Verwaltungsgebiet (ADR 0020)."""

import csv
import json
import sqlite3
import zipfile
from contextlib import closing
from datetime import UTC, datetime

import pytest

from parkraum.tools import EXPORT_LAYERS

STATISTICS = "select {} from api.statistics where name = '{}'"


def rectangle(west, east):
    return (west, -200), (east, -200), (east, 200), (west, 200)


def build_town(osm):
    """Zwei Ortsteile einer Stadt, die Grenze liegt bei x = 100."""
    osm.boundary("Stadt", *rectangle(-100, 300), admin_level="8")
    osm.boundary("West", *rectangle(-100, 100), admin_level="10")
    osm.boundary("Ost", *rectangle(100, 300), admin_level="10")
    return osm


def calculate(run):
    query = run()
    return lambda columns, name: query(STATISTICS.format(columns, name))[0]


@pytest.fixture
def town(osm):
    return build_town(osm)


@pytest.fixture
def statistics(run, command):
    def execute():
        query = calculate(run)
        assert command("statistics")[0] == 0
        return query

    return execute


def test_each_space_counts_where_it_lies(town, statistics):
    town.way((50, 0), (200, 0), parking__left="lane")
    query = statistics()

    west, east, whole = (query("capacity", name)[0] for name in ("West", "Ost", "Stadt"))
    assert (west, east) == (9, 19)
    assert whole == west + east == query("capacity", "test")[0]


def test_coverage_leaves_out_pedestrian_zones(osm, run):
    town = build_town(osm)
    town.way((-50, 0), (50, 0), parking__left="lane", parking__right="no")
    town.way((-50, 100), (50, 100))
    town.way((-50, -100), (50, -100), highway="pedestrian")
    query = calculate(run)

    assert query("kerb_km, kerb_recorded_km, coverage_percent", "West") == pytest.approx(
        (0.4, 0.2, 50), rel=0.01
    )
    assert query("kerb_km, coverage_percent, capacity", "Ost") == (0, None, 0)


def test_capacity_is_split_by_position_and_orientation(osm, run):
    town = build_town(osm)
    places = [("lane", "parallel"), ("street_side", "diagonal"), ("on_kerb", "perpendicular")]
    places += [("half_on_kerb", "parallel"), ("shoulder", "parallel"), ("yes", "parallel")]
    for number, (position, orientation) in enumerate(places):
        y = -175 + 70 * number
        tags = {"parking__left": position, "parking__left__orientation": orientation}
        town.way((-90, y), (90, y), **tags)
    query = calculate(run)

    positions = ("lane", "street_side", "half_on_kerb", "on_kerb", "shoulder", "other")
    orientations = ("parallel", "diagonal", "perpendicular", "unknown")
    (total, on_kerb) = query("capacity, capacity_on_kerb", "West")
    by_position = query(", ".join(f"capacity_position_{p}" for p in positions), "West")
    by_orientation = query(", ".join(f"capacity_orientation_{o}" for o in orientations), "West")

    assert min(by_position) > 0
    assert sum(by_position) == total
    assert by_position[2] + by_position[3] == on_kerb
    assert by_orientation[0] == by_position[0] + by_position[2] + sum(by_position[4:])
    assert by_orientation[1:] == (by_position[1], by_position[3], 0)


def test_capacity_is_split_by_rules(osm, run):
    town = build_town(osm)
    rules = [
        {"parking__left__fee": "no"},
        {"parking__left__fee": "yes"},
        {"parking__left__fee": "yes", "parking__left__zone": "12"},
        {"parking__left__access": "private"},
        {
            "parking__left": "half_on_kerb",
            "parking__left__orientation": "parallel",
            "parking__left__restriction": "loading_only",
        },
    ]
    for number, tags in enumerate(rules):
        town.way(
            (-50, number * 30 - 60), (50, number * 30 - 60), **{"parking__left": "lane", **tags}
        )
    query = calculate(run)

    total, *by_management = query(
        "capacity, capacity_free, capacity_paid, capacity_mixed, capacity_residents,"
        " capacity_management_unknown",
        "West",
    )
    assert total == 5 * 19
    assert by_management == [19, 19, 19, 0, 38]
    assert query(
        "capacity_public, capacity_restricted, capacity_on_kerb, capacity_estimated", "West"
    ) == (4 * 19, 2 * 19, 19, total)


def test_reserved_spaces_are_not_free(osm, run):
    """Ein Ladeplatz mit fee=no kostet nichts, steht aber nicht allen offen."""
    town = build_town(osm)
    rules = [
        {"parking__left__fee": "no"},
        {"parking__left__fee": "no", "parking__left__restriction": "charging_only"},
        {"parking__left__fee": "no", "parking__left__disabled": "private"},
        {"parking__left__fee": "no", "parking__left__maxstay": "2 h"},
        {"parking__left__fee": "yes"},
        {},
    ]
    for number, tags in enumerate(rules):
        town.way(
            (-50, number * 30 - 90), (50, number * 30 - 90), **{"parking__left": "lane", **tags}
        )
    query = calculate(run)
    total, *by_rule = query(
        "capacity, capacity_rule_free, capacity_rule_paid, capacity_rule_mixed,"
        " capacity_rule_residents, capacity_rule_reserved, capacity_rule_unknown",
        "West",
    )
    assert by_rule == [2 * 19, 19, 0, 0, 2 * 19, 19]
    assert sum(by_rule) == total
    # Die Bewirtschaftung selbst bleibt, wie sie in OSM steht.
    assert query("capacity_free", "West") == (4 * 19,)


def test_strips_without_capacity_are_visible(osm, run):
    town = build_town(osm)
    town.way((-50, 0), (50, 0), parking__left="lane", parking__left__orientation="kreuz und quer")
    query = calculate(run)
    assert query("parking_km, parking_km_without_capacity, capacity", "West") == pytest.approx(
        (0.1, 0.1, 0), rel=0.01
    )


def test_lots_are_counted_separately(osm, run):
    town = build_town(osm)
    town.way((-50, 0), (50, 0))
    town.area(-50, 100, 50, 20, parking="surface", capacity="44", access="yes")
    town.area(20, 100, 50, 20, parking="surface")
    query = calculate(run)
    assert query("capacity, lot_capacity, lot_capacity_public, lot_capacity_estimated", "West") == (
        0,
        79,
        44,
        35,
    )


def test_only_places_inside_a_region_are_listed(conn, town, command, tmp_path):
    """Halb berechnete Gebiete hätten zu kleine Summen."""
    town.way((-50, 0), (50, 0), parking__left="lane")
    town.way((150, 0), (250, 0), parking__left="lane")
    command("import", town.write(tmp_path / "stadt.osm"))
    relation = conn.execute("select relation_id from osm.boundary where name = 'West'").fetchone()
    command("region", "add", "westen", "--relation", relation[0])
    command("process")
    command("statistics")
    names = "select name, regions, capacity from api.statistics order by id"
    assert conn.execute(names).fetchall() == [
        ("westen", ["westen"], 19),
        ("West", ["westen"], 19),
    ]


def test_incomplete_boundaries_are_left_out(osm, run):
    """Am Rand eines Ausschnitts bliebe von Brandenburg nur das Loch um Berlin übrig."""
    town = build_town(osm)
    town.boundary("Land", *rectangle(-100, 300), missing=True, admin_level="4")
    town.way((-50, 0), (50, 0), parking__left="lane")
    query = calculate(run)
    assert query("count(*)", "Land") == (0,)
    assert query("count(*)", "Stadt") == (1,)


def test_waiting_cells_are_reported(conn, town, statistics, command):
    town.way((-50, 0), (50, 0), parking__left="lane")
    query = statistics()
    assert query("open_cells", "West") == (0,)
    conn.execute("update meta.cell set queued_at = now()")
    assert "noch nicht aktuell" in command("statistics")[1]
    assert query("open_cells", "West")[0] > 0


GEOMETRY_TYPES = {
    "segment": "LINESTRING",
    "space": "POINT",
    "parking_entrance": "POINT",
    "statistics": "MULTIPOLYGON",
}


def test_every_export_names_its_source_and_columns(town, run, command, tmp_path):
    town.way((-50, 0), (50, 0), parking__left="lane")
    run()
    source = "© OpenStreetMap-Mitwirkende"
    for file_format in ("geojson", "gpkg"):
        assert command("export", tmp_path, "--format", file_format)[0] == 0

    features = json.loads((tmp_path / "statistics.geojson").read_text())["features"]
    names = {feature["properties"]["name"] for feature in features}
    assert names == {"test", "Stadt", "West", "Ost"}
    for path in tmp_path.glob("*.geojson"):
        collection = json.loads(path.read_text(encoding="utf-8"))
        assert source in collection["attribution"], path.name
        assert "ODbL" in collection["license"], path.name
    files = sorted(tmp_path.glob("*.gpkg"))
    assert len(files) == len(EXPORT_LAYERS)
    for path in files:
        with closing(sqlite3.connect(path)) as file:
            [(description,)] = file.execute(
                "select description from gpkg_contents where data_type = 'features'"
            )
            [(metadata,)] = file.execute(
                "select metadata from gpkg_metadata where metadata like '%QUELLE%'"
            )
            [(geometry,)] = file.execute("select geometry_type_name from gpkg_geometry_columns")
        # Nur wo die Datenbank mehrere Arten erlaubt, bleibt der Typ offen.
        assert geometry == GEOMETRY_TYPES.get(path.stem, "GEOMETRY"), path.name
        assert source in description, path.name
        assert "ODbL" in description, path.name
        assert source in metadata, path.name
        # QGIS sucht den Stil unter dem Namen der Tabelle.
        with closing(sqlite3.connect(path)) as file:
            styled = file.execute("select 1 from gpkg_contents where table_name = 'layer_styles'")
            assert bool(styled.fetchall()) == (path.stem != "statistics"), path.name
            if path.stem != "statistics":
                assert file.execute(
                    "select f_table_name, f_geometry_column, useAsDefault from layer_styles"
                    " inner join gpkg_geometry_columns on table_name = f_table_name"
                    " and column_name = f_geometry_column"
                ).fetchall() == [(path.stem, "geom", 1)]
    with zipfile.ZipFile(tmp_path / "statistics.xlsx") as file:
        assert 'name="Quelle"' in file.read("xl/workbook.xml").decode()
        assert 'name="Erläuterung"' in file.read("xl/workbook.xml").decode()
        sheet = file.read("xl/sharedStrings.xml").decode()
    # CSV bleibt eine reine Tabelle, dafür liegt die Angabe daneben.
    note = (tmp_path / "QUELLE.txt").read_text(encoding="utf-8")
    for text in (sheet, note):
        assert source in text
        assert "nur innerhalb einer Ebene summieren" in text
    assert "ODbL" in note
    # Jede Spalte braucht einen Kommentar in core.sql.
    with (tmp_path / "statistics.csv").open(encoding="utf-8") as file:
        rows = {row["name"]: row for row in csv.DictReader(file)}
    assert rows["West"]["capacity"] == "19"
    assert "geom" not in rows["West"]
    assert [name for name in rows["West"] if f"\n{name}: " not in note] == []


def test_poorly_recorded_places_are_not_comparable(osm, run):
    """West ist ganz erfasst, Ost zur Hälfte. Ohne Straßen gibt es nichts zu vergleichen."""
    town = build_town(osm)
    town.boundary("Leer", *rectangle(-300, -110), admin_level="10")
    town.way((-50, 0), (50, 0), parking__left="lane", parking__right="no")
    town.way((150, 0), (250, 0), parking__left="lane")
    query = calculate(run)
    assert query("coverage_percent, is_comparable", "West") == (100, True)
    assert query("coverage_percent, is_comparable", "Ost") == (50, False)
    assert query("coverage_percent, is_comparable", "Leer") == (None, False)


def test_kerb_is_split_by_status(osm, run):
    town = build_town(osm)
    town.way((-50, 0), (50, 0), parking__left="lane", parking__right="no")
    town.way((-50, 60), (50, 60), parking__left="separate")
    query = calculate(run)
    total, *by_status = query(
        "kerb_km, kerb_parking_km, kerb_no_parking_km, kerb_separate_km, kerb_unknown_km", "West"
    )
    assert by_status == pytest.approx([0.1] * 4, rel=0.01)
    assert sum(by_status) == pytest.approx(total, abs=0.002)


def test_special_spaces_are_counted(osm, run):
    town = build_town(osm)
    rules = [
        {"parking__left__disabled": "designated"},
        {"parking__left__disabled": "private"},
        {"parking__left__restriction": "charging_only"},
        {"parking__left__restriction": "loading_only"},
        {"parking__left__restriction__conditional": "loading_only @ (Mo-Fr 08:00-18:00)"},
        {"parking__left__maxstay__conditional": "2 h @ (Mo-Fr 08:00-18:00)"},
        {},
    ]
    for number, tags in enumerate(rules):
        town.way(
            (-50, number * 30 - 90), (50, number * 30 - 90), **{"parking__left": "lane", **tags}
        )
    query = calculate(run)
    assert query("capacity, capacity_disabled, capacity_disabled_private", "West") == (
        7 * 19,
        2 * 19,
        19,
    )
    assert query("capacity_loading, capacity_charging, capacity_car_sharing", "West") == (19, 19, 0)
    # Zeitweise Regeln stehen getrennt von den dauerhaften.
    assert query(
        "capacity_restricted, capacity_restricted_temporary, capacity_loading_temporary", "West"
    ) == (4 * 19, 2 * 19, 19)


def test_area_of_spaces_follows_their_orientation(osm, run):
    town = build_town(osm)
    town.way((-50, 0), (50, 0), parking__left="lane", parking__left__orientation="parallel")
    town.way((-50, 60), (50, 60), parking__left="lane", parking__left__orientation="perpendicular")
    query = calculate(run)
    parallel, perpendicular, area = query(
        "capacity_orientation_parallel, capacity_orientation_perpendicular, capacity_area_m2",
        "West",
    )
    assert min(parallel, perpendicular) > 0
    assert area == round(parallel * 5.2 * 2 + perpendicular * 2.5 * 5)


def test_age_of_the_osm_data_is_shown(conn, town, statistics, command):
    town.way((-50, 0), (50, 0), parking__left="lane")
    query = statistics()
    conn.execute("delete from osm.osm2pgsql_properties where property = 'current_timestamp'")
    command("statistics")
    assert query("osm_timestamp", "West") == (None,)
    conn.execute(
        "insert into osm.osm2pgsql_properties values ('current_timestamp', '2026-12-01T10:00:00Z')"
    )
    command("statistics")
    assert query("osm_timestamp", "West") == (datetime(2026, 12, 1, 10, tzinfo=UTC),)


def test_statistics_need_a_result(conn, command):
    code, output = command("statistics")
    assert (code, "Zuerst `parkraum process`" in output) == (1, True)
