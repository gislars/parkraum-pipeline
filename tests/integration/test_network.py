"""Straßennetz mit Parkdaten von Kreuzung zu Kreuzung (ADR 0037)."""

import pytest

from parkraum import pipeline, regions, tools
from parkraum.config import load_parameters

SECTIONS = "select {} from core.street_section order by {}"


def crossing(osm, x, name):
    """Querstraße nach beiden Seiten"""
    osm.way((x, -80), (x, 0), (x, 80), name=name)


def test_section_reaches_from_crossing_to_crossing(osm, run):
    # OSM teilt die Straße mitten im Block, einmal davon umgedreht.
    osm.way((0, 0), (60, 0), name="Allee", parking__both="lane")
    osm.way((100, 0), (60, 0), name="Allee", parking__both="lane", surface="asphalt")
    osm.way((100, 0), (200, 0), name="Allee", parking__left="lane", parking__right="no")
    crossing(osm, 0, "West")
    crossing(osm, 100, "Mitte")
    crossing(osm, 200, "Ost")
    query = run()

    a, b, c = osm.node((0, 0)), osm.node((100, 0)), osm.node((200, 0))
    rows = query(
        "select id, length_m, from_street, to_street from core.street_section"
        " where name = 'Allee' order by id"
    )
    assert [(row[0], round(row[1]), {*row[2:]}) for row in rows] == sorted(
        [
            (f"{min(a, b)}-{max(a, b)}-Allee", 100, {"West", "Mitte"}),
            (f"{min(b, c)}-{max(b, c)}-Allee", 100, {"Mitte", "Ost"}),
        ]
    )
    # Kein Stellplatz geht verloren oder zählt doppelt.
    (total,) = query("select sum(capacity) from core.segment")[0]
    for table in ("street_section", "street_section_side", "network_edge", "network_strip"):
        assert query(f"select sum(capacity) from core.{table}") == [(total,)], table
    # Im zweiten Abschnitt wird nur auf der Nordseite geparkt.
    sides = query(
        "select compass, capacity > 0 from core.street_section_side"
        f" where street_section_id like '%-{max(b, c)}-Allee' order by compass"
    )
    assert sides == [("N", True), ("S", False)]


def test_both_carriageways_are_one_section(osm, run):
    osm.way((0, 0), (200, 0), name="Allee", oneway="yes", parking__right="lane")
    osm.way((200, 15), (0, 15), name="Allee", oneway="yes", parking__right="lane")
    osm.way((0, -80), (0, 0), (0, 15), (0, 80), name="West")
    osm.way((200, -80), (200, 0), (200, 15), (200, 80), name="Ost")
    query = run()

    ((length, is_dual, capacity, median),) = query(
        "select length_m, is_dual_carriageway, capacity, capacity_median"
        " from core.street_section where name = 'Allee'"
    )
    # Die Länge zählt einmal, die Stellplätze beider Fahrbahnen zusammen.
    assert (round(length), is_dual, median) == (200, True, 0)
    assert query("select sum(capacity) from core.segment") == [(capacity,)]
    edges = query(
        "select street_section_id, is_dual_carriageway from core.network_edge where name = 'Allee'"
    )
    assert len(edges) == 2
    assert len(set(edges)) == 1
    # Die Stücke zwischen den Fahrbahnen gehören zur Kreuzung.
    connectors = "select count(*) from core.network_edge where is_connector"
    assert query(connectors) == [(2,)]


def test_ids_do_not_depend_on_how_the_street_is_split(osm, run):
    # Zweimal dieselbe Straße: links ein Way, rechts drei, der mittlere umgedreht.
    osm.way((0, 0), (90, 0), name="Allee", parking__both="lane")
    osm.way((0, 300), (30, 300), name="Allee", parking__both="lane")
    osm.way((60, 300), (30, 300), name="Allee", parking__both="lane")
    osm.way((60, 300), (90, 300), name="Allee", parking__both="lane")
    for y in (0, 300):
        crossing_at = [osm.way((x, y - 80), (x, y), (x, y + 80), name="Quer") for x in (0, 90)]
        assert len(crossing_at) == 2
    query = run()

    ends = [sorted((osm.node((0, y)), osm.node((90, y)))) for y in (0, 300)]
    found = query("select id, capacity from core.street_section where name = 'Allee' order by id")
    assert [row[0] for row in found] == sorted(f"{a}-{b}-Allee" for a, b in ends)
    assert found[0][1] == found[1][1]


def test_parallel_ways_between_the_same_crossings_stay_apart(osm, run):
    osm.way((0, 0), (0, 60), (100, 60), (100, 0), name="Ring")
    osm.way((0, 0), (0, -60), (100, -60), (100, 0), name="Ring")
    osm.way((-80, 0), (0, 0), name="West")
    osm.way((100, 0), (180, 0), name="Ost")
    query = run()

    a, b = sorted((osm.node((0, 0)), osm.node((100, 0))))
    found = query("select id from core.street_section where name = 'Ring' order by id")
    assert found == [(f"{a}-{b}-Ring-N",), (f"{a}-{b}-Ring-S",)]


def test_change_of_name_ends_a_section_but_driveways_do_not(osm, run):
    osm.way((0, 0), (50, 0), (100, 0), name="Alt", parking__both="lane")
    osm.way((100, 0), (200, 0), name="Neu", parking__both="lane")
    osm.way((50, 0), (50, 60), highway="service", parking__both="lane")
    query = run()

    assert query("select name, round(length_m) from core.street_section order by name") == [
        ("Alt", 100),
        ("Neu", 100),
    ]
    kinds = query("select kind, count(*) from core.network_node group by kind order by kind")
    assert kinds == [("change", 1), ("end", 2)]


def test_a_loop_without_crossing_is_kept(osm, run):
    osm.way((0, 0), (50, 0), (50, 50), (0, 50), (0, 0), name="Ring", parking__right="lane")
    query = run()

    assert query(SECTIONS.format("name, round(length_m)", "id")) == [("Ring", 200)]
    assert query("select sum(capacity) from core.street_section") == query(
        "select sum(capacity) from core.segment"
    )


def test_strips_lie_on_their_edge(osm, run):
    osm.way((0, 0), (100, 0), name="Allee", parking__both="no")
    osm.way((100, 0), (200, 0), name="Allee", parking__right="lane", parking__left="no")
    query = run()

    ((start, end, side),) = query("select start_m, end_m, side from core.network_strip")
    # Der Von-Knoten liegt im Westen, geparkt wird nur in der zweiten Hälfte.
    assert (start, end) == pytest.approx((100, 200), abs=6)
    assert side == "right"


def test_only_what_is_restricted_counts_as_restricted(osm, run):
    osm.way((0, 0), (100, 0), name="Frei", parking__right="lane", parking__left="no")
    osm.way(
        (0, 100),
        (100, 100),
        name="Laden",
        parking__left="no",
        parking__right="lane",
        parking__right__restriction__conditional="loading_only @ (Mo-Fr 07:00-17:00)",
    )
    query = run()

    names = "capacity, capacity_unrestricted, capacity_restricted_temporary"
    rows = query(SECTIONS.format(f"{names}, capacity_loading_temporary", "name"))
    (free, laden) = rows
    assert free[0] > 0
    assert free == (free[0], free[0], 0, 0)
    assert laden == (laden[0], 0, laden[0], laden[0])


@pytest.fixture
def border(conn, osm, tmp_path):
    """Zwei Regionen mit gemeinsamer Grenze bei 15,03° Ost, darüber eine lange Straße."""
    # Zwischen den Kreuzungen liegen 6 km in drei Ways. Beide Enden sind weit von der Grenze weg.
    long = {"name": "Landstraße", "highway": "tertiary"}
    osm.way((-1000, 0), (1000, 0), **long)
    osm.way((1000, 0), (3000, 0), **long, surface="asphalt")
    osm.way((3000, 0), (5000, 0), **long)
    crossing(osm, -1000, "West")
    crossing(osm, 5000, "Ost")
    tools.import_osm(conn, osm.write(tmp_path / "border.osm"))
    regions.add_bbox(conn, "west", "14.9,52.4,15.03,52.6")
    regions.add_bbox(conn, "ost", "15.03,52.4,15.2,52.6")
    assert pipeline.process(conn, load_parameters()).failures == {}
    pipeline.refresh_network(conn, load_parameters())
    return conn


def test_region_does_not_change_ids(border, osm):
    ends = sorted((osm.node((-1000, 0)), osm.node((5000, 0))))
    found = border.execute(
        "select region, id, round(length_m::numeric, -1) from core.street_section"
        " where name = 'Landstraße'"
    ).fetchall()
    # Sie steht nur in der Region, in der ihre Mitte liegt, dort aber ganz.
    assert found == [("west", "{}-{}-Landstraße".format(*ends), 6000)]


def test_new_run_replaces_the_old_one(border, command):
    tables = ("street_section", "street_section_side", "network_edge", "network_node")
    counts = [f"select count(*) from core.{table}" for table in tables]
    before = [border.execute(sql).fetchone() for sql in counts]
    # die Landstraße und ihre Querstraße zu beiden Seiten
    code, output = command("network")
    assert (code, output.splitlines()[-1]) == (0, "west: 3 Straßenabschnitte, 0 Stellplätze")
    assert [border.execute(sql).fetchone() for sql in counts] == before
    regions.remove(border, "west")
    pipeline.refresh_network(border, load_parameters())
    assert border.execute("select distinct region from core.street_section").fetchall() == [
        ("ost",)
    ]
