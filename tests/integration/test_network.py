"""Straßennetz mit Parkdaten von Kreuzung zu Kreuzung (ADR 0037)."""

import sqlite3
from contextlib import closing
from itertools import pairwise

import pytest

from parkraum import pipeline, regions, tools
from parkraum.config import load_parameters
from parkraum.tools import NETWORK_LAYERS
from tests.integration.test_data_model import DOCUMENT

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


def test_street_stays_whole_where_only_its_type_changes(osm, run):
    osm.way((0, 0), (40, 0), name="Allee", parking__both="lane")
    osm.way((40, 0), (130, 0), name="Allee", highway="living_street", parking__both="lane")
    crossing(osm, 0, "West")
    crossing(osm, 130, "Ost")
    query = run()

    a, b = sorted((osm.node((0, 0)), osm.node((130, 0))))
    ((key, highway, is_mixed, is_dual, *streets),) = query(
        "select id, highway, is_highway_mixed, is_dual_carriageway, from_street, to_street"
        " from core.street_section where name = 'Allee'"
    )
    # Es gilt der Typ mit der größten Länge.
    assert (key, highway, is_mixed, is_dual) == (f"{a}-{b}-Allee", "living_street", True, False)
    assert {*streets} == {"West", "Ost"}
    ((length, capacity, density, lines),) = query(
        "select length_m, capacity, capacity_per_100_m, st_numgeometries(geom)"
        " from core.street_section where name = 'Allee'"
    )
    # Zwei Stücke hintereinander sind keine zwei Fahrbahnen, die Länge zählt ganz.
    assert (round(length), lines) == (130, 1)
    assert density == pytest.approx(100 * capacity / length, abs=0.1)
    assert query("select sum(capacity) from core.segment") == [(capacity,)]
    # Im Netz hat jede Kante genau einen Typ.
    edges = "select highway, round(length_m) from core.network_edge where name = 'Allee' order by 1"
    assert query(edges) == [("living_street", 90), ("residential", 40)]


def test_street_stays_whole_where_oneway_begins(osm, run):
    osm.way((0, 0), (60, 0), name="Allee", parking__both="lane")
    osm.way((60, 0), (100, 0), name="Allee", oneway="yes", parking__both="lane")
    query = run()

    rows = "select round(length_m), is_highway_mixed, is_dual_carriageway from core.street_section"
    assert query(rows) == [(100, False, False)]


def test_pedestrian_street_stays_apart(osm, run):
    osm.way((0, 0), (60, 0), name="Allee", parking__both="lane")
    osm.way((60, 0), (200, 0), name="Allee", highway="pedestrian")
    query = run()

    rows = "select highway, round(length_m) from core.street_section order by highway"
    assert query(rows) == [("pedestrian", 140), ("residential", 60)]


def test_short_piece_of_another_type_belongs_to_the_street(osm, run):
    # 15 m ohne Stellplätze wären für sich ein Stück im Inneren der Kreuzung.
    osm.way((0, 0), (15, 0), name="Allee", parking__both="no")
    osm.way((15, 0), (100, 0), name="Allee", highway="living_street", parking__both="lane")
    crossing(osm, 0, "West")
    crossing(osm, 100, "Ost")
    query = run()

    rows = "select round(length_m), is_highway_mixed from core.street_section where name = 'Allee'"
    assert query(rows) == [(100, True)]
    assert query("select count(*) from core.network_edge where is_connector") == [(0,)]


def test_both_carriageways_stay_one_section_where_the_type_changes(osm, run):
    osm.way((0, 0), (70, 0), name="Allee", oneway="yes", parking__right="lane")
    osm.way((70, 0), (200, 0), name="Allee", oneway="yes", highway="tertiary")
    osm.way((200, 15), (70, 15), name="Allee", oneway="yes", highway="tertiary")
    osm.way((70, 15), (0, 15), name="Allee", oneway="yes", parking__right="lane")
    osm.way((0, -80), (0, 0), (0, 15), (0, 80), name="West")
    osm.way((200, -80), (200, 0), (200, 15), (200, 80), name="Ost")
    query = run()

    rows = "round(length_m), highway, is_highway_mixed, is_dual_carriageway, capacity_median"
    assert query(f"select {rows} from core.street_section where name = 'Allee'") == [
        (200, "tertiary", True, True, 0)
    ]


def test_carriageways_stay_one_section_in_a_bend(osm, run):
    # Die Gegenfahrbahn liegt außen im Bogen und damit rechts der Sehne.
    osm.way((0, 0), (60, 35), (140, 35), (200, 0), name="Allee", oneway="yes")
    osm.way((205, 12), (143, 48), (57, 48), (-5, 12), name="Allee", oneway="yes")
    osm.way((5, -80), (0, 0), (-5, 12), (-10, 80), name="West")
    osm.way((195, -80), (200, 0), (205, 12), (210, 80), name="Ost")
    query = run()

    rows = "select is_dual_carriageway, st_numgeometries(geom) from core.street_section"
    assert query(f"{rows} where name = 'Allee'") == [(True, 2)]


def test_carriageway_on_the_right_is_another_street(osm, run):
    # Linksverkehr gibt es hier nicht: Das sind zwei Nebenfahrbahnen.
    osm.way((200, 0), (100, -30), (0, 0), name="Allee", oneway="yes")
    osm.way((0, 15), (100, -15), (200, 15), name="Allee", oneway="yes")
    osm.way((0, -80), (0, 0), (0, 15), (0, 80), name="West")
    osm.way((200, -80), (200, 0), (200, 15), (200, 80), name="Ost")
    query = run()

    rows = "select is_dual_carriageway from core.street_section where name = 'Allee'"
    assert query(rows) == [(False,), (False,)]


def fork(osm, x, end, **tags):
    """Ab x teilt sich die Allee bis zum Ende in zwei Fahrbahnen."""
    osm.way((x, 0), (x + 20, -6), (end, -6), name="Allee", oneway="yes", **tags)
    osm.way((end, 6), (x + 20, 6), (x, 0), name="Allee", oneway="yes", **tags)


def test_street_stays_whole_where_it_splits_into_carriageways(osm, run):
    osm.way((0, 0), (100, 0), name="Allee", parking__both="lane")
    fork(osm, 100, 250, parking__right="lane")
    crossing(osm, 0, "West")
    osm.way((250, -80), (250, -6), (250, 6), (250, 80), name="Ost")
    query = run()

    ((length, is_dual, capacity, *streets),) = query(
        "select length_m, is_dual_carriageway, capacity, from_street, to_street"
        " from core.street_section where name = 'Allee'"
    )
    # 100 m ungeteilt, dahinter zählen beide Fahrbahnen zusammen einmal.
    assert (round(length), is_dual) == (251, True)
    assert {*streets} == {"West", "Ost"}
    assert query("select sum(capacity) from core.segment") == [(capacity,)]
    ends = query("select from_geom, to_geom from core.street_section where name = 'Allee'")
    assert len({*ends[0]}) == 2


def test_mostly_undivided_street_does_not_count_as_dual(osm, run):
    # Sonst zeichnete die Karte auch das lange ungeteilte Stück so schmal wie eine Fahrbahn.
    osm.way((0, 0), (200, 0), name="Allee", parking__both="lane")
    fork(osm, 200, 280, parking__right="lane")
    crossing(osm, 0, "West")
    osm.way((280, -80), (280, -6), (280, 6), (280, 80), name="Ost")
    query = run()

    rows = "select is_dual_carriageway, round(length_m), st_numgeometries(geom)"
    assert query(f"{rows} from core.street_section where name = 'Allee'") == [(False, 281, 3)]


@pytest.mark.parametrize("link", [{"name": "Allee"}, {"highway": "secondary_link"}])
def test_a_turning_lane_does_not_end_the_section(osm, run, link):
    for a, b in ((0, 100), (100, 200)):
        osm.way((a, 0), (b, 0), name="Allee", oneway="yes", parking__right="lane")
        osm.way((b, 15), (a, 15), name="Allee", oneway="yes", parking__right="lane")
    osm.way((100, 0), (100, 15), **link)
    osm.way((0, -80), (0, 0), (0, 15), (0, 80), name="West")
    osm.way((200, -80), (200, 0), (200, 15), (200, 80), name="Ost")
    query = run()

    rows = "select round(length_m), from_street, to_street from core.street_section"
    ((length, *streets),) = query(f"{rows} where name = 'Allee'")
    assert (length, {*streets}) == (200, {"West", "Ost"})


def test_an_island_does_not_end_the_section(osm, run):
    # Die Fahrbahnen neben der Insel sind kurz und ohne Stellplätze.
    osm.way((0, 0), (100, 0), name="Allee", parking__both="lane")
    osm.way((100, 0), (110, -3), (120, 0), name="Allee", oneway="yes", parking__both="no")
    osm.way((120, 0), (110, 3), (100, 0), name="Allee", oneway="yes", parking__both="no")
    osm.way((120, 0), (220, 0), name="Allee", parking__both="lane")
    crossing(osm, 0, "West")
    crossing(osm, 220, "Ost")
    query = run()

    rows = "select round(length_m), from_street, to_street from core.street_section"
    ((length, *streets),) = query(f"{rows} where name = 'Allee'")
    assert (length, {*streets}) == (200, {"West", "Ost"})


def test_a_side_street_of_the_same_name_is_a_crossing(osm, run):
    osm.way((0, 0), (100, 0), (200, 0), name="Allee", parking__both="lane")
    osm.way((100, 0), (100, 80), name="Allee", parking__both="lane")
    query = run()

    assert query("select count(*) from core.street_section") == [(3,)]


@pytest.mark.parametrize("tags", [{"name": "Quer"}, {"name": "Allee"}, {"highway": "tertiary"}])
def test_crossing_a_wide_median_is_no_section(osm, run, tags):
    osm.way((0, 0), (100, 0), (200, 0), name="Allee", oneway="yes", parking__right="lane")
    osm.way((200, 35), (100, 35), (0, 35), name="Allee", oneway="yes", parking__right="lane")
    osm.way((100, 0), (100, 35), **tags)
    osm.way((100, -80), (100, 0), name="Quer")
    osm.way((100, 35), (100, 115), name="Quer")
    query = run()

    connectors = "select round(length_m) from core.network_edge where is_connector"
    assert query(connectors) == [(35,)]
    rows = "select round(length_m) from core.street_section where name = '{}' order by 1"
    assert query(rows.format("Quer")) == [(80,), (80,)]
    assert query(rows.format("Allee")) == [(100,), (100,)]


def test_short_street_or_one_with_parking_stays_a_section(osm, run):
    # Geparkt wird auf dem Mittelstreifen.
    osm.way((0, 0), (100, 0), (200, 0), name="Allee", oneway="yes")
    osm.way((200, 35), (100, 35), (0, 35), name="Allee", oneway="yes")
    osm.way((100, 0), (100, 35), name="Platz", parking__both="lane")
    # Verbindet zwei verschiedene Straßen.
    osm.way((0, 300), (100, 300), (200, 300), name="Nord")
    osm.way((0, 335), (100, 335), (200, 335), name="Süd")
    osm.way((100, 300), (100, 335), name="Gasse")
    query = run()

    rows = "select name from core.street_section where name in ('Platz', 'Gasse') order by name"
    assert query(rows) == [("Gasse",), ("Platz",)]
    assert query("select count(*) from core.network_edge where is_connector") == [(0,)]


@pytest.mark.parametrize("tags", [{"junction": "circular"}, {"junction": "roundabout"}])
def test_ring_around_a_square_stays_a_section(osm, run, tags):
    osm.way((0, 0), (100, 0), name="Allee", oneway="yes")
    osm.way((100, 35), (0, 35), name="Allee", oneway="yes")
    osm.way((100, 0), (100, 35), name="Platz", **tags)
    osm.way((100, 35), (135, 35), (135, 0), (100, 0), name="Platz", **tags)
    query = run()

    rows = "select round(length_m) from core.street_section where name = 'Platz' order by 1"
    assert query(rows) == [(35,), (105,)]


def test_street_bending_into_its_other_carriageway_keeps_its_length(osm, run):
    # Am Ende führt die Allee als Gegenverkehr über den Mittelstreifen zurück.
    osm.way((0, 0), (200, 0), name="Allee", oneway="yes")
    osm.way((200, 35), (0, 35), name="Allee", oneway="yes")
    osm.way((200, 0), (200, 35), name="Allee")
    osm.way((0, -80), (0, 0), (0, 35), (0, 80), name="West")
    osm.way((200, 0), (200, -80), name="Ost")
    query = run()

    # Zweimal 200 m zählen halb, dazu das Stück am Ende.
    rows = "select round(length_m) from core.street_section where name = 'Allee'"
    assert query(rows) == [(235,)]


def test_main_carriageway_beside_the_others_stays_apart(osm, run):
    # Die ungeteilte Hauptfahrbahn liegt zwischen den Nebenfahrbahnen, zusammen zählte die Länge
    # doppelt.
    osm.way((100, 0), (300, 0), name="Allee")
    fork(osm, 100, 300, parking__right="lane")
    osm.way((300, -80), (300, -6), (300, 0), (300, 6), (300, 80), name="Ost")
    query = run()

    rows = "select is_dual_carriageway, round(length_m / 10) from core.street_section"
    assert query(f"{rows} where name = 'Allee' order by 1") == [(False, 20), (True, 20)]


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


def test_region_does_not_change_a_section_with_forks(conn, osm, tmp_path):
    # Weit hinter der Grenze teilt sich die Straße, beide Kreuzungen liegen außerhalb.
    osm.way((-1000, 0), (4000, 0), name="Allee", highway="tertiary")
    fork(osm, 4000, 5000, highway="tertiary")
    osm.way((5000, -80), (5000, -6), (5000, 6), (5000, 80), name="Ost")
    crossing(osm, -1000, "West")
    tools.import_osm(conn, osm.write(tmp_path / "fork.osm"))
    regions.add_bbox(conn, "west", "14.9,52.4,15.03,52.6")
    assert pipeline.process(conn, load_parameters()).failures == {}
    pipeline.refresh_network(conn, load_parameters())

    rows = "select round(length_m::numeric, -1), to_street, from_street from core.street_section"
    ((length, *streets),) = conn.execute(f"{rows} where name = 'Allee'").fetchall()
    assert (length, {*streets}) == (6000, {"West", "Ost"})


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


def test_removed_region_leaves_nothing_behind(border):
    regions.remove(border, "west")
    for table in regions.NETWORK_TABLES:
        rows = border.execute(f"select count(*) from core.{table} where region = 'west'")
        assert rows.fetchone() == (0,), table


def test_view_shows_a_section_of_two_regions_once(border):
    # Liegt ganz in der Region west
    regions.add_bbox(border, "mitte", "14.95,52.4,15.02,52.6")
    assert pipeline.process(border, load_parameters()).failures == {}
    pipeline.refresh_network(border, load_parameters())
    (stored, single), (shown,) = (
        border.execute(f"select {sql}").fetchone()
        for sql in (
            "count(*), count(distinct id) from core.street_section",
            "count(*) from api.street_section",
        )
    )
    assert stored > single == shown
    # Auch das Fenster zählt jeden Parkstreifen nur einmal.
    wrong = border.execute(
        "select s.id, s.capacity, d.capacity from api.street_section as s"
        " cross join lateral (select coalesce(sum(capacity), 0) as capacity"
        " from api.street_section_details(s.id)) as d where s.capacity != d.capacity"
    )
    assert wrong.fetchall() == []


def test_only_changed_streets_get_new_tiles(conn, run, osm, versions):
    osm.way((0, 0), (100, 0), name="Allee", parking__left="lane")
    osm.way((5000, 0), (5100, 0), name="Weg", parking__left="lane")
    run()
    pipeline.refresh_network(conn, load_parameters())
    first = versions()
    pipeline.refresh_network(conn, load_parameters())
    assert versions() == first
    conn.execute("update core.street_section set capacity = 99 where name = 'Weg'")
    pipeline.refresh_network(conn, load_parameters())
    after = versions()
    changed = [key for key in after if after[key] != first.get(key)]
    # Bis Zoom 15 je Stufe höchstens zwei Kacheln, die andere Straße liegt 5 km entfernt.
    at_15 = [key for key in changed if key[0] == 15]
    assert 1 <= len(at_15) <= 2
    assert len([key for key in first if key and key[0] == 15]) > len(at_15)


def test_window_of_a_section_finds_sides_and_strips(conn, run, osm):
    osm.way(
        (0, 0),
        (100, 0),
        name="Allee",
        parking__right="lane",
        parking__right__restriction__conditional="no_stopping @ (Mo-Fr 07:00-18:00)",
        parking__left="no",
    )
    run()
    pipeline.refresh_network(conn, load_parameters())
    ((section, capacity),) = conn.execute("select id, capacity from api.street_section").fetchall()
    rows = conn.execute(
        "select compass, capacity, restrictions_temporary, restriction_conditional"
        " from api.street_section_details(%s) order by compass",
        (section,),
    )
    assert rows.fetchall() == [
        ("N", None, None, None),
        ("S", capacity, ["no_stopping"], "no_stopping @ (Mo-Fr 07:00-18:00)"),
    ]


def test_window_of_a_section_splits_by_street_type(conn, run, osm):
    osm.way((0, 0), (40, 0), name="Allee", parking__both="lane")
    osm.way((40, 0), (130, 0), name="Allee", highway="living_street", parking__both="lane")
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute(
        "select d.highway, count(distinct d.edge_id), max(round(d.length_m)), sum(d.capacity) > 0"
        " from api.street_section as s"
        " cross join lateral api.street_section_details(s.id) as d group by 1 order by 1"
    )
    assert rows.fetchall() == [("living_street", 1, 90, True), ("residential", 1, 40, True)]


def test_window_tells_missing_data_from_no_parking(conn, run, osm):
    osm.way((0, 0), (100, 0), name="Allee", parking__right="lane")
    osm.way((0, 500), (100, 500), name="Weg", parking__right="lane", parking__left="no")
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute(
        "select s.name, d.compass, d.capacity > 0, d.coverage_percent from api.street_section as s"
        " cross join lateral api.street_section_details(s.id) as d order by s.name, d.compass"
    )
    assert rows.fetchall() == [
        ("Allee", "N", None, 0),
        ("Allee", "S", True, 100),
        ("Weg", "N", None, 100),
        ("Weg", "S", True, 100),
    ]


def test_window_knows_when_parking_costs_and_is_closed(conn, run, osm):
    osm.way(
        (0, 0),
        (100, 0),
        name="Allee",
        parking__right="lane",
        parking__right__fee="yes",
        parking__right__fee__conditional="no @ (Su)",
        parking__right__access__conditional="no @ (Mo-Fr 08:00-18:00)",
    )
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute(
        "select d.fee, d.fee_conditional, d.access_conditional from api.street_section as s"
        " cross join lateral api.street_section_details(s.id) as d where d.capacity > 0"
    )
    assert rows.fetchall() == [("yes", "no @ (Su)", "no @ (Mo-Fr 08:00-18:00)")]


def test_window_names_what_a_space_is_reserved_for(conn, run, osm):
    osm.way(
        (0, 0),
        (100, 0),
        name="Allee",
        parking__right="lane",
        parking__right__disabled="designated",
    )
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute(
        "select d.parking_rule, d.restrictions from api.street_section as s"
        " cross join lateral api.street_section_details(s.id) as d where d.capacity > 0"
    )
    assert rows.fetchall() == [("reserved", ["disabled"])]


@pytest.mark.parametrize(
    ("points", "expected"),
    [
        # Schleife: Die Enden liegen nebeneinander, die Straße läuft hinunter und wieder hinauf.
        ([(0, 0), (0, -150), (60, -150), (60, 0)], {"W", "S", "E"}),
        # Ein leichter Bogen behält zwei Seiten.
        ([(0, 0), (60, -10), (120, -40)], {"S"}),
    ],
)
def test_side_of_a_strip_follows_the_bends_of_the_street(conn, run, osm, points, expected):
    """Geparkt wird nur außen, jedes Stück ist ein eigener Way."""
    for start, end in pairwise(points):
        osm.way(start, end, name="Allee", parking__right="lane", parking__left="no")
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute(
        "select d.compass, d.capacity from api.street_section as s"
        " cross join lateral api.street_section_details(s.id) as d where s.name = 'Allee'"
    ).fetchall()
    assert {compass for compass, capacity in rows if capacity} == expected
    # Die Innenseite der Schleife hat keine Himmelsrichtung, die des Bogens schon.
    empty = {compass for compass, capacity in rows if capacity is None}
    assert empty == ({None} if len(expected) > 1 else {"N"})
    single = conn.execute(
        "select distinct d.compass from api.segment as s"
        " cross join lateral api.segment_side(s.id::text) as d"
    )
    assert {compass for (compass,) in single} == expected


def test_side_of_a_strip_does_not_depend_on_the_direction_of_the_way(conn, run, osm):
    osm.way((0, 0), (100, 0), name="Allee", parking__right="lane")
    osm.way((100, 500), (0, 500), name="Weg", parking__left="lane")
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute(
        "select s.name, s.side, d.compass, d.is_median from api.segment as s"
        " cross join lateral api.segment_side(s.id::text) as d order by s.name"
    )
    assert rows.fetchall() == [("Allee", "right", "S", False), ("Weg", "left", "S", False)]
    assert conn.execute("select * from api.segment_side('x')").fetchall() == []


def test_published_network_has_planner_statistics(conn, run, osm):
    """Ohne sie liest das Fenster der Karte ganze Tabellen, bis Autovacuum sie nachholt."""
    osm.way((0, 0), (100, 0), name="Allee", parking__both="lane")
    run()
    pipeline.refresh_network(conn, load_parameters())
    rows = conn.execute("select distinct tablename from pg_stats where schemaname = 'core'")
    assert {name for (name,) in rows} >= {
        "street_section",
        "street_section_side",
        "network_edge",
        "network_node",
        "network_strip",
    }


def test_window_of_a_section_names_its_osm_objects(conn, run, osm):
    """Auch Ways ohne Parkstreifen, denn der Abschnitt besteht aus allen zusammen."""
    first = osm.way((0, 0), (60, 0), name="Allee", parking__left="lane", parking__right="separate")
    second = osm.way((60, 0), (100, 0), name="Allee", parking__both="no")
    area = osm.area(20, -4, 20, 2, parking="lane", capacity="3")
    run()
    pipeline.refresh_network(conn, load_parameters())
    ((section,),) = conn.execute("select id from api.street_section").fetchall()
    rows = conn.execute(
        "select distinct (select array_agg(w order by w) from unnest(way_ids) as w),"
        " way_id, area_id, node_id from api.street_section_details(%s)"
        " where capacity > 0 order by area_id nulls first",
        (section,),
    ).fetchall()
    ways = sorted([first, second])
    assert rows == [(ways, first, None, None), (ways, first, area, None)]


def test_download_holds_every_layer_with_style_and_descriptions(border, command, tmp_path):
    code, output = command("export", tmp_path, "--region", "west")
    assert code == 0, output

    with closing(sqlite3.connect(tmp_path / "west" / "street_network_west.gpkg")) as file:
        layers = dict(
            file.execute(
                "select table_name, description from gpkg_contents where data_type = 'features'"
            )
        )
        assert layers.keys() == NETWORK_LAYERS.keys()
        assert all("© OpenStreetMap-Mitwirkende" in text for text in layers.values())
        styled = file.execute(
            "select f_table_name, length(styleQML) > 0 from layer_styles where useAsDefault"
        ).fetchall()
        assert dict(styled) == dict.fromkeys(NETWORK_LAYERS, 1)
        types = dict(
            file.execute("select table_name, geometry_type_name from gpkg_geometry_columns")
        )
        assert types["street_section"] == "MULTILINESTRING"
        assert types["network_node"] == "POINT"

        manual = DOCUMENT.read_text(encoding="utf-8").partition("\n## Straßennetz\n")[2]
        manual = manual.partition("\n## api.region\n")[0]
        for layer in layers:
            columns = {row[1] for row in file.execute(f"pragma table_info({layer})")}
            described = dict(
                file.execute(
                    "select column_name, description from gpkg_data_columns where table_name = ?",
                    (layer,),
                )
            )
            assert columns - {"fid", "geom"} == described.keys(), layer
            assert all(described.values()), layer
            assert {name for name in described if f"`{name}`" not in manual} == set(), layer

        # Abschnitt, Kante und Knoten gehören über ihre Kennungen zusammen.
        rows = file.execute(
            "select s.name, s.length_m between 5990 and 6010, n.kind from street_section as s"
            " inner join network_edge as e on e.street_section_id = s.id"
            " inner join network_node as n on n.id = e.from_node_id"
            " where s.name = 'Landstraße'"
        ).fetchall()
        assert rows == [("Landstraße", 1, "junction")]
