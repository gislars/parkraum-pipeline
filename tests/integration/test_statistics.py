"""Kennzahlen je Region und Verwaltungsgebiet (ADR 0020)."""

import csv
import json
import zipfile

import pytest

STATISTICS = "select {} from api.statistics where name = '{}'"


def rectangle(west, east):
    return (west, -200), (east, -200), (east, 200), (west, 200)


@pytest.fixture
def town(osm):
    """Zwei Ortsteile einer Stadt, die Grenze liegt bei x = 100."""
    osm.boundary("Stadt", *rectangle(-100, 300), admin_level="8")
    osm.boundary("West", *rectangle(-100, 100), admin_level="10")
    osm.boundary("Ost", *rectangle(100, 300), admin_level="10")
    return osm


@pytest.fixture
def statistics(run, command):
    def calculate():
        query = run()
        assert command("statistics")[0] == 0
        return lambda columns, name: query(STATISTICS.format(columns, name))[0]

    return calculate


def test_each_space_counts_where_it_lies(town, statistics):
    town.way((50, 0), (200, 0), parking__left="lane")
    query = statistics()

    west, east, whole = (query("capacity", name)[0] for name in ("West", "Ost", "Stadt"))
    assert (west, east) == (9, 19)
    assert whole == west + east == query("capacity", "test")[0]


def test_coverage_leaves_out_pedestrian_zones(town, statistics):
    town.way((-50, 0), (50, 0), parking__left="lane", parking__right="no")
    town.way((-50, 100), (50, 100))
    town.way((-50, -100), (50, -100), highway="pedestrian")
    query = statistics()

    assert query("kerb_km, kerb_recorded_km, coverage_percent", "West") == pytest.approx(
        (0.4, 0.2, 50), rel=0.01
    )
    assert query("kerb_km, coverage_percent, capacity", "Ost") == (0, None, 0)


def test_capacity_is_split_by_position_and_orientation(town, statistics):
    places = [("lane", "parallel"), ("street_side", "diagonal"), ("on_kerb", "perpendicular")]
    places += [("half_on_kerb", "parallel"), ("shoulder", "parallel"), ("yes", "parallel")]
    for number, (position, orientation) in enumerate(places):
        y = -175 + 70 * number
        tags = {"parking__left": position, "parking__left__orientation": orientation}
        town.way((-90, y), (90, y), **tags)
    query = statistics()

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


def test_capacity_is_split_by_rules(town, statistics):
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
    query = statistics()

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


def test_strips_without_capacity_are_visible(town, statistics):
    town.way((-50, 0), (50, 0), parking__left="lane", parking__left__orientation="kreuz und quer")
    query = statistics()
    assert query("parking_km, parking_km_without_capacity, capacity", "West") == pytest.approx(
        (0.1, 0.1, 0), rel=0.01
    )


def test_lots_are_counted_separately(town, statistics):
    town.way((-50, 0), (50, 0))
    town.area(-50, 100, 50, 20, parking="surface", capacity="44", access="yes")
    town.area(20, 100, 50, 20, parking="surface")
    query = statistics()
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


def test_incomplete_boundaries_are_left_out(town, statistics):
    """Am Rand eines Ausschnitts bliebe von Brandenburg nur das Loch um Berlin übrig."""
    town.boundary("Land", *rectangle(-100, 300), missing=True, admin_level="4")
    town.way((-50, 0), (50, 0), parking__left="lane")
    query = statistics()
    assert query("count(*)", "Land") == (0,)
    assert query("count(*)", "Stadt") == (1,)


def test_waiting_cells_are_reported(conn, town, statistics, command):
    town.way((-50, 0), (50, 0), parking__left="lane")
    query = statistics()
    assert query("open_cells", "West") == (0,)
    conn.execute("update meta.cell set queued_at = now()")
    assert "noch nicht aktuell" in command("statistics")[1]
    assert query("open_cells", "West")[0] > 0


def test_export_refreshes_and_writes_tables(town, run, command, tmp_path):
    town.way((-50, 0), (50, 0), parking__left="lane")
    run()
    code, output = command("export", tmp_path, "--format", "geojson", "--region", "test")
    assert (code, "statistics.csv" in output) == (0, True)

    target = tmp_path / "test"
    features = json.loads((target / "statistics.geojson").read_text())["features"]
    assert {feature["properties"]["name"] for feature in features} == {
        "test", "Stadt", "West", "Ost",
    }  # fmt: skip
    with (target / "statistics.csv").open(encoding="utf-8") as file:
        rows = {row["name"]: row for row in csv.DictReader(file)}
    assert rows["West"]["capacity"] == "19"
    assert "geom" not in rows["West"]
    assert zipfile.is_zipfile(target / "statistics.xlsx")


def test_statistics_need_a_result(conn, command):
    code, output = command("statistics")
    assert (code, "Zuerst `parkraum process`" in output) == (1, True)
