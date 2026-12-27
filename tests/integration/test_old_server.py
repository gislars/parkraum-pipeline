"""Die Schnittstelle des alten Kartenservers, wie Webseite und Atlas sie lesen (ADR 0021)."""

import json
import re
from datetime import datetime

import pytest

from tests.integration.osm import OsmFile

# Aufgenommen am 24.12.2026 aus den TileJSON-Dateien des alten Servers. `numeric` und `text`
# kommen in Kacheln als Text an, darauf verlassen sich die Filter der Karte.
COLUMNS = {
    "parking_segments": {
        "osm_type": "bpchar", "osm_id": "int8", "side": "text", "highway": "text",
        "highway_name": "text", "operator_type": "text", "highway_width_proc": "numeric",
        "highway_width_proc_effective": "numeric", "surface": "text", "position": "text",
        "orientation": "text", "capacity_osm": "float8", "source_capacity_osm": "text",
        "capacity": "float8", "source:capacity": "text", "width": "numeric", "offset": "numeric",
        "length": "float8", "length_per_capacity": "float8", "capacity_status": "text",
        "parking_access_type": "text", "condition_class": "_text",
    },
    "parking_segments_label": {
        "osm_type": "bpchar", "osm_id": "int8", "side": "text", "highway": "text",
        "highway_name": "text", "operator_type": "text", "highway_width_proc": "numeric",
        "highway_width_proc_effective": "numeric", "surface": "text", "position": "text",
        "orientation": "text", "capacity_osm": "float8", "source_capacity_osm": "text",
        "capacity": "float8", "source:capacity": "text", "width": "numeric", "offset": "numeric",
        "length": "float8", "length_per_capacity": "float8", "angle": "float8",
    },
    "parking_poly": {
        "osm_type": "bpchar", "osm_id": "int8", "amenity": "text", "access": "text",
        "disabled": "text", "capacity": "numeric", "parking": "text", "building": "text",
        "surface": "text", "operator_type": "text", "parking_orientation": "text",
        "area": "float4", "capacity_source": "text", "parking_access_type": "text",
    },
    "boundaries_stats": {
        "id": "int4", "name": "text", "admin_level": "numeric", "area_sqkm": "numeric",
        "street_side_km": "numeric", "lane_km": "numeric", "on_kerb_km": "numeric",
        "half_on_kerb_km": "numeric", "d_other_km": "numeric", "sum_km": "numeric",
        "length_wo_dual_carriageway": "numeric", "done_percent": "numeric",
    },
}  # fmt: skip
BUFFERS = {
    "buffer_amenity_parking_points", "buffer_amenity_parking_poly", "buffer_driveways",
    "buffer_highways", "buffer_kerb_intersections", "buffer_obstacle",
    "buffer_pedestrian_crossings", "buffer_pt_bus", "buffer_pt_tram", "buffer_ramps",
}  # fmt: skip


def test_columns_and_types_stay_the_same(run, osm):
    osm.way((0, 0), (100, 0))
    query = run()
    found = {}
    for view, column, kind in query(
        "select table_name, column_name, udt_name from information_schema.columns"
        " where table_schema = 'processing'"
    ):
        found.setdefault(view, {})[column] = kind
    for view, expected in COLUMNS.items():
        assert expected.items() <= found[view].items(), view
    assert {"id", "geom"} <= found["parking_segments"].keys()


def test_every_layer_has_a_known_geometry(run, osm):
    """Ohne Koordinatensystem oder mit zwei Geometrien liefert der Kachelserver nichts."""
    osm.way((0, 0), (100, 0))
    query = run()
    layers = query(
        "select f_table_name, srid from public.geometry_columns where f_table_schema = 'processing'"
    )
    assert len({name for name, _ in layers}) == len(layers)
    assert BUFFERS | COLUMNS.keys() <= {name for name, _ in layers}
    assert {srid for _, srid in layers} == {4326}


def test_segments_show_bans_and_gaps(run, osm):
    osm.way((0, 0), (100, 0), parking__left="lane", parking__right="no")
    osm.way((0, 200), (100, 200), highway="pedestrian")
    osm.way((0, 400), (100, 400))
    query = run()
    assert query(
        "select capacity_status, position, capacity, count(*)"
        " from processing.parking_segments group by 1, 2, 3 order by 1"
    ) == [
        ("data_missing", None, None, 2),
        ("no_parking", "no", None, 1),
        ("processed", "lane", 19, 1),
    ]
    assert query("select count(*) = count(distinct id) from processing.parking_segments") == [
        (True,)
    ]
    assert query("select count(*) from processing.parking_spaces") == [(19,)]
    assert query("select count(*) from processing.parking_lanes") == [(6,)]


@pytest.mark.parametrize(("side", "direction"), [("left", 1), ("right", -1)])
def test_label_lies_beside_the_strip(run, osm, side, direction):
    osm.way((0, 0), (100, 0), **{f"parking__{side}": "lane"})
    query = run()
    [(shift, angle)] = query(
        "select (st_y(l.geom) - st_y(st_centroid(s.geom))) * 111278, l.angle"
        " from processing.parking_segments_label as l inner join api.segment as s using (id)"
    )
    assert shift == pytest.approx(3.6 * direction, abs=0.05)
    assert angle == pytest.approx(0, abs=0.1)


def test_free_lane_is_carriageway_without_strips(run, osm):
    osm.way(
        (0, 0), (100, 0), width="9", parking__both="lane", parking__both__orientation="parallel"
    )
    query = run()
    assert query(
        "select distinct highway_width_proc::text, highway_width_proc_effective::text"
        " from processing.parking_segments"
    ) == [("9", "5")]


def test_areas_include_street_side_and_lots(run, osm):
    osm.way((0, 0), (100, 0), parking__right="separate")
    osm.area(20, -9, 30, 2)
    osm.area(0, 100, 50, 20, parking="surface", capacity="44", access="private")
    query = run()
    assert query(
        "select parking, capacity::text, access, parking_orientation, capacity_source"
        " from processing.parking_poly order by parking"
    ) == [
        ("street_side", "5", None, "parallel", "estimated"),
        ("surface", "44", "private", None, "tag"),
    ]


def test_too_short_strips_have_no_capacity(run, osm):
    """Der Atlas zeichnet und beschriftet alles, was eine Kapazität hat, auch 0."""
    osm.way((0, 0), (3, 0), parking__left="lane")
    query = run()
    assert query("select capacity from api.segment") == [(0,)]
    assert query(
        "select capacity_status, capacity from processing.parking_segments where side = 'left'"
    ) == [("segment_too_small", None)]
    assert query("select count(*) from processing.parking_segments_label") == [(0,)]


def test_buffers_are_split_by_kind(run, osm):
    osm.way((0, 0), (150, 0), (200, 0), parking__both="lane")
    osm.way((150, 0), (150, 50), highway="service", service="driveway")
    osm.node((50, 0), highway="crossing")
    osm.node((20, 5), amenity="bicycle_parking", position="lane")
    osm.node((80, 5), natural="tree", **{"obstacle:parking": "yes"})
    query = run()
    found = {name for name in BUFFERS if query(f"select 1 from processing.{name} limit 1")}
    assert found == {
        "buffer_amenity_parking_points", "buffer_driveways", "buffer_obstacle",
        "buffer_pedestrian_crossings",
    }  # fmt: skip


def test_data_date_is_the_description(run, osm, command):
    osm.way((0, 0), (100, 0))
    query = run()
    date = "select obj_description('processing.parking_segments'::regclass)"
    [(first,)] = query(date)
    command("process")
    [(second,)] = query(date)
    assert first < second
    assert second.endswith("+00")


@pytest.fixture
def city(osm: OsmFile):
    corners = (-500, -500), (500, -500), (500, 500), (-500, 500)
    osm.boundary("Bad Stadt", *corners, admin_level="9")
    osm.boundary("Ortsteil", *corners, admin_level="10")
    osm.boundary("Block", *corners, admin_level="11")
    osm.way((0, 0), (100, 0), parking__left="lane", parking__right="no")
    osm.way((0, 100), (100, 100), parking__both="half_on_kerb")
    osm.way((0, 200), (300, 200))
    return osm


def test_statistics_count_roads(run, command, city):
    query = run()
    command("statistics")
    assert query(
        "select admin_level::text, lane_km::text, half_on_kerb_km::text, d_other_km::text,"
        " sum_km::text, length_wo_dual_carriageway::text, done_percent::text"
        " from processing.boundaries_stats order by id"
    ) == [
        ("9", "0.1", "0.1", "0.3", "0.5", "0.5", "40.0"),
        ("10", "0.1", "0.1", "0.3", "0.5", "0.5", "40.0"),
    ]


def test_downloads_keep_names_and_index(conn, command, city, tmp_path):
    command("import", city.write(tmp_path / "stadt.osm"))
    [(relation,)] = conn.execute(
        "select relation_id from osm.boundary where name = 'Bad Stadt'"
    ).fetchall()
    command("region", "add", "bad_stadt", "--relation", relation)
    command("region", "add", "am_rand", "--bbox", "15.0001,52.4999,15.001,52.5001")
    command("process")
    target = tmp_path / "downloads"
    code, output = command("downloads", target, "--url", "https://karten.test/", "--jobs", "2")
    assert code == 0, output

    index = json.loads((target / "exports.json").read_text(encoding="utf-8"))
    regions = {region["name"]: region for region in index["regions"]["region"]}
    assert index["export_url_prefix"] == "https://karten.test/export/"
    assert regions["bad_stadt"]["label"] == "Bad Stadt"
    assert regions["am_rand"]["label"] == "Am-Rand"
    # So baut die Projektseite die Adressen zusammen (data/fetchRegions.ts).
    for name, region in regions.items():
        for entry in region["exports"]:
            dataset = "region" if entry["name"] == "summary" else entry["name"]
            assert (target / name / f"{dataset}_{name}.{entry['file_type']}").stat().st_size > 0
    # Auch die neuen Dateien nennen die Region, nur die Begleitdateien nicht.
    names = {path.name for path in (target / "bad_stadt").iterdir()}
    assert {"segment_bad_stadt.gpkg", "statistics_bad_stadt.xlsx"} <= names
    notes = {"README.txt", "QUELLE.txt", "history.json", "files.json"}
    assert {name for name in names if "_bad_stadt." not in name} == notes
    # Die README beschreibt jede Datei und nennt keine, die fehlt.
    readme = (target / "bad_stadt" / "README.txt").read_text(encoding="utf-8")
    described = dict(re.findall(r"^  (\S+) +(.+)$", readme, re.MULTILINE))
    assert readme.startswith("Parkraum-Daten: Bad Stadt\n")
    assert set(described) == names - {"README.txt"}
    assert "None" not in described.values()
    # Die Website zeigt dieselbe Liste, ohne die Dateien, die sie nur selbst liest.
    listing = json.loads((target / "bad_stadt" / "files.json").read_text(encoding="utf-8"))
    listed = {file["name"]: file for section in listing["sections"] for file in section["files"]}
    assert datetime.fromisoformat(listing["created_at"]).tzinfo
    assert f"Erstellt: {listing['created_at']}\n" in readme
    assert "osm_timestamp" in listing
    assert set(listed) == set(described) - {"history.json", "files.json"}
    for name, file in listed.items():
        assert file["text"] == described[name]
        assert file["bytes"] == (target / "bad_stadt" / name).stat().st_size
    assert "ODbL" in (target / "bad_stadt" / "QUELLE.txt").read_text(encoding="utf-8")

    summary = json.loads(
        (target / "bad_stadt" / "region_bad_stadt.geojson").read_text(encoding="utf-8")
    )
    west, south, east, north = map(float, re.findall(r"[\d.]+", summary["bbox"]))
    assert summary["bbox"].startswith("BOX(")
    assert west < east
    assert south < north
    assert summary["center"]["coordinates"] == pytest.approx(
        [(west + east) / 2, (south + north) / 2]
    )
    assert datetime.fromisoformat(summary["timestamp_export"]).tzinfo
    assert "timestamp_osm" in summary
    [stadt, ortsteil] = summary["features"]
    assert stadt["properties"]["done_percent"] == 40
    assert stadt["properties"]["geom_label"]["type"] == "Point"
    assert [child["properties"]["name"] for child in stadt["properties"]["childs"]] == ["Ortsteil"]
    assert ortsteil["properties"]["childs"] is None
    outline = json.loads(
        (target / "am_rand" / "region_am_rand.geojson").read_text(encoding="utf-8")
    )
    assert outline["features"][0]["geometry"]["type"] == "MultiPolygon"
