"""Laufende Aktualisierung: Warteschlange, Diffs und Gleichheit mit dem Vollauf."""

import random
from types import SimpleNamespace

import pytest

from parkraum import cli, tools
from parkraum.config import load_parameters
from parkraum.pipeline import process
from tests.integration.town import build_town, contents, edit_town

# Alle Ergebnisse mit gerundeten Maßen, in fester Reihenfolge.
SNAPSHOT = [
    "select id, status, orientation, width_m, round(length_m::numeric, 2),"
    " st_astext(st_snaptogrid(geom, 1e-6)) from core.kerb_line order by id",
    "select id, way_id, side, area_id, node_id, name, position, orientation, capacity,"
    " capacity_source, management, restrictions, restrictions_temporary, access_type, is_staggered,"
    " is_remnant, disabled, round(length_m::numeric, 2), st_astext(st_snaptogrid(geom, 1e-6))"
    " from core.segment order by id",
    "select id, segment_id, round(angle_deg::numeric, 1), st_astext(st_snaptogrid(geom, 1e-6))"
    " from core.space order by id",
    "select strip_id, reason, count(*), round(sum(st_area(geom::geography))::numeric, 0)"
    " from core.cutout group by 1, 2 order by 1, 2",
    "select id, kind, capacity, capacity_source, access_type, round(area_m2::numeric, 1),"
    " st_astext(st_snaptogrid(geom, 1e-6)) from core.parking_lot order by id",
    "select id, kind, access_type from core.parking_entrance order by id",
    "select osm_type, osm_id, side, code, st_astext(st_snaptogrid(geom, 1e-6))"
    " from core.tag_issue order by 1, 2, 3, 4",
]


def snapshot(query):
    return [query(sql) for sql in SNAPSHOT]


@pytest.mark.parametrize("seed", [1, 2])  # zwei kurze Läufe nebeneinander statt eines langen
def test_updates_give_the_same_result_as_a_full_run(  # noqa: PLR0913, PLR0917
    conn, run, osm, diff_server, versions, monkeypatch, seed
):
    """Dabei verliert jede Kartenkachel mit geändertem Inhalt ihre Gültigkeit (ADR 0023)."""
    rng = random.Random(seed)  # noqa: S311 - nur Testdaten
    streets, areas = build_town(osm, rng)
    query = run()
    assert query("select count(*) from meta.cell")[0][0] > 3
    # Einzeln gerechnet zeigt sich, ob eine Kachel ihr Umfeld vollständig kennt.
    for step, batch_size in enumerate((100, 1)):
        before = osm.objects()
        previous, old_tiles, old_versions = snapshot(query), contents(query), versions()
        edit_town(osm, rng, streets, areas)
        if step == 1:
            # Verschiebt den Anfang von Straßen, auch in eine andere Kachel.
            osm.move((0, 300), (-900, 320))
        diff_server.publish(osm, before)
        tools.update(conn, diff_server.url)
        with monkeypatch.context() as patch:
            patch.setattr("parkraum.pipeline.BATCH_SIZE", batch_size)
            assert process(conn, load_parameters()).failures == {}
        updated = snapshot(query)
        assert updated != previous

        tiles, new_versions = contents(query), versions()
        changed = {key[1:] for key in old_tiles | tiles if old_tiles.get(key) != tiles.get(key)}
        assert changed
        assert new_versions[None] == old_versions[None]
        assert {key for key in changed if new_versions.get(key) == old_versions.get(key)} == set()

        # Dasselbe Ergebnis noch einmal macht keine Kachel ungültig.
        assert process(conn, load_parameters(), everything=True).failures == {}
        assert snapshot(query) == updated
        assert versions() == new_versions


def test_carport_counts_again_once_the_area_below_is_private(conn, run, osm, diff_server):
    osm.way((0, 0), (100, 0), width="6", parking__left="separate")
    area = osm.area(20, 4, 16, 5, orientation="perpendicular")
    roof = (22, 5), (33, 5), (33, 10), (22, 10), (22, 5)
    osm.way(*roof, highway="", building="carport", capacity="4")
    query = run()
    lots = "select kind, capacity from api.parking_lot"
    assert query(lots) == []
    before = osm.objects()
    osm.tag(area, access="private")
    diff_server.publish(osm, before)
    tools.update(conn, diff_server.url)
    process(conn, load_parameters())
    assert query(lots) == [("carport", 4)]


def test_area_without_orientation_follows_a_changed_street(conn, run, osm, diff_server):
    street = osm.way((0, 0), (100, 0), width="10", parking__left="separate")
    osm.area(20, 5, 20, 5, orientation=None)
    query = run()
    orientation = "select distinct orientation from api.segment"
    assert query(orientation) == [("perpendicular",)]
    before = osm.objects()
    osm.tag(street, parking__left="street_side", parking__left__orientation="diagonal")
    diff_server.publish(osm, before)
    tools.update(conn, diff_server.url)
    process(conn, load_parameters())
    assert query(orientation) == [("diagonal",)]


def test_only_changed_cells_are_calculated(conn, run, osm, command, diff_server):
    streets = [osm.way((x, 0), (x + 100, 0), parking__both="lane") for x in range(0, 9000, 1500)]
    query = run()
    before = osm.objects()
    osm.tag(streets[2], parking__left="no")
    diff_server.publish(osm, before)

    assert command("update", "--server", diff_server.url)[0] == 0
    assert "1 Kacheln" in command("process")[1]
    assert query("select count(*) from api.segment") == [(11,)]
    # Ohne Neues gibt es keinen Lauf.
    assert command("update", "--server", diff_server.url)[0] == 0
    assert "Nichts zu tun" in command("process")[1]


def test_area_at_a_driveway_moves_to_a_new_street(conn, run, osm, diff_server):
    """Erst mit der Straße hat die Fläche einen eigenen Bordstein, ohne sie wieder die Zufahrt."""
    driveway = osm.way((0, 0), (100, 0), highway="service")
    osm.area(20, 4, 30, 2)
    query = run()
    way = "select way_id from core.segment"
    assert query(way) == [(driveway,)]

    before = osm.objects()
    street = osm.way((0, 12), (100, 12), width="10", parking__right="separate")
    diff_server.publish(osm, before)
    tools.update(conn, diff_server.url)
    process(conn, load_parameters())
    assert query(way) == [(street,)]

    before = osm.objects()
    osm.delete(street)
    diff_server.publish(osm, before)
    tools.update(conn, diff_server.url)
    process(conn, load_parameters())
    assert query(way) == [(driveway,)]


def test_area_on_the_carriageway_reaches_the_far_end_of_the_street(conn, run, osm, diff_server):
    """Sie verschiebt den Bordstein des ganzen Ways und damit auch weit entfernte Kreuzungen."""
    # Ohne oneway verschiebt einseitiges Längsparken den Bordstein nicht (ADR 0008).
    osm.way((0, 0), (2000, 0), width="10", oneway="yes", parking__left="separate")
    crossing = osm.way((2000, 0), (2000, 60), parking__both="lane")
    osm.way((2000, 0), (2000, -60))
    area = osm.area(50, 3, 20, 2, parking="lane")
    query = run()
    length = f"select round(min(length_m)::numeric) from core.segment where way_id = {crossing}"
    before = query(length)

    objects = osm.objects()
    osm.delete(area)
    diff_server.publish(osm, objects)
    tools.update(conn, diff_server.url)
    assert process(conn, load_parameters()).failures == {}
    updated = snapshot(query)
    assert query(length)[0][0] == before[0][0] + 1
    assert process(conn, load_parameters(), everything=True).failures == {}
    assert snapshot(query) == updated


def test_new_street_in_region_is_picked_up(conn, run, osm, diff_server):
    osm.way((0, 0), (100, 0), parking__both="lane")
    query = run()
    before = osm.objects()
    osm.way((5000, 0), (5100, 0), parking__both="lane")
    osm.way((500_000, 0), (500_100, 0), parking__both="lane")  # außerhalb jeder Region
    diff_server.publish(osm, before)
    tools.update(conn, diff_server.url)
    process(conn, load_parameters())
    assert query("select count(*) from api.segment") == [(4,)]


def test_several_jobs_give_the_same_result(conn, run, osm, monkeypatch):
    build_town(osm, random.Random(3))  # noqa: S311 - nur Testdaten
    query = run()
    before = snapshot(query)
    monkeypatch.setattr("parkraum.pipeline.BATCH_SIZE", 1)
    result = process(conn, load_parameters(), jobs=4, everything=True)
    assert result.failures == {}
    assert (result.cells,) == query("select count(*) from meta.cell")[0]
    assert snapshot(query) == before


@pytest.mark.parametrize("has_area", [True, False])
def test_remnant_does_not_depend_on_the_batch(conn, run, osm, monkeypatch, has_area):
    """Bei x = 497 beginnt eine neue Kachel, das Reststück liegt davor und sein Nachbar dahinter."""
    parking = {"width": "10", "parking__left": "lane", "parking__left__orientation": "parallel"}
    if has_area:
        osm.way((400, 0), (523, 0), **parking)
        osm.area(500, 5, 20, 2)
    else:
        osm.way((494, 0), (497.5, 0), **{**parking, "parking__left": "on_kerb"})
        osm.way((497.5, 0), (560, 0), **parking)
    query = run()
    remnants = "select capacity, is_remnant from api.segment where capacity = 0"
    assert query(remnants) == [(0, True)]
    monkeypatch.setattr("parkraum.pipeline.BATCH_SIZE", 1)
    process(conn, load_parameters(), everything=True)
    assert query(remnants) == [(0, True)]


@pytest.mark.parametrize("is_own_street_split", [True, False])
def test_split_junction_does_not_depend_on_the_batch(
    conn, run, osm, monkeypatch, is_own_street_split
):
    """Bei x = 497 beginnt eine neue Kachel, nur der Parkstreifen liegt davor.

    Die Straße, die ihn kürzt, berührt ihn nicht: Dazwischen liegt noch ein kurzer Way.
    """
    width = {"width": "11"}
    parking = {**width, "parking__both": "lane", "parking__both__orientation": "parallel"}
    if is_own_street_split:
        street = osm.way((400, 0), (492, 0), **parking)
        # Anders beparkt, denn gleiche Streifen lädt schon `meta.strip_chain`.
        osm.way((500, 0), (492, 0), **{**parking, "parking__both": "half_on_kerb"})
        osm.way((500, 80), (500, 0), (500, -80), **width)
    else:
        street = osm.way((400, 0), (500, 0), (600, 0), **parking)
        osm.way((500, 4), (500, 0), (500, -4), **width)
        osm.way((500, 4), (500, 80), **width)
        osm.way((500, -4), (500, -80), **width)
    query = run()
    cells = f"select count(distinct cell_x) from core.kerb_line where way_id {{}} {street}"
    assert query(cells.format("=")) == query(cells.format("!=")) == [(1,)]
    assert query("select count(distinct cell_x) from core.kerb_line") == [(2,)]
    lengths = (
        f"select st_length(geom::geography) from api.segment where way_id = {street} order by id"
    )
    assert query(lengths)[0] == (pytest.approx(89.5, abs=0.3),)

    before = snapshot(query)
    monkeypatch.setattr("parkraum.pipeline.BATCH_SIZE", 1)
    assert process(conn, load_parameters(), everything=True).failures == {}
    assert snapshot(query) == before


def test_broken_cell_keeps_old_result_and_others_continue(conn, run, osm, command):
    streets = [osm.way((x, 0), (x + 100, 0), parking__both="lane") for x in range(0, 6000, 1500)]
    query = run()
    conn.execute("update osm.road set name = 'neu'")
    conn.execute(
        f"alter table core.segment add constraint test check (way_id != {streets[1]}) not valid"
    )
    code, output = command("process", "--all")
    assert (code, "1 Kacheln sind gescheitert" in output) == (1, True)
    assert "1 gescheitert" in command("region", "list")[1]
    assert query("select name, count(*) from api.segment group by 1 order by 1") == [
        ("neu", 6),
        (None, 2),
    ]

    conn.execute("alter table core.segment drop constraint test")
    assert command("process", "--retry")[0] == 0
    assert query("select distinct name from api.segment") == [("neu",)]


@pytest.mark.parametrize("table", ["core.segment", "osm.crossing"])
@pytest.mark.parametrize("state", ["53100", "57014"])
def test_temporary_failure_stops_the_run_and_cells_keep_waiting(  # noqa: PLR0913, PLR0917 - Fixtures
    conn, run, osm, command, versions, table, state
):
    """Volle Platte oder abgebrochene Abfrage: Die Kachel kann nichts dafür (Klassen 53, 57, 58)."""
    osm.way((0, 0), (100, 0), parking__both="lane")
    broken = osm.way((3000, 0), (3100, 0), parking__both="lane")
    osm.node((3050, 0), highway="crossing")
    query = run()
    conn.execute(
        "create or replace function public.fail() returns boolean language plpgsql as"
        f" $$ begin raise exception 'Störung' using errcode = '{state}'; end $$"
    )
    if table == "core.segment":  # beim Veröffentlichen
        conn.execute(
            f"alter table {table} add constraint test"
            f" check (way_id != {broken} or public.fail()) not valid"
        )
    else:  # in einer Stufe
        conn.execute(
            f"alter table {table} rename to crossing_table;"
            f" create view {table} as select * from osm.crossing_table where public.fail()"
        )
    conn.execute("update osm.road set name = 'neu'")
    before = versions()

    code, output = command("process", "--all")

    assert (code, "Störung" in output, "warten weiter" in output) == (1, True, True)
    assert query("select count(*) from meta.cell where error is not null") == [(0,)]
    assert query("select status from meta.run order by id desc limit 1") == [("failed",)]
    waiting = query("select count(*) from meta.cell where queued_at is not null")
    if table == "core.segment":
        # Die andere Kachel ist fertig, und auch die Karte weiß davon.
        assert waiting == [(1,)]
        assert versions() != before


def test_follow_writes_downloads_in_every_run(one_street, command, monkeypatch, diff_server):
    """Bei gleichem Takt darf die Dauer des Schreibens keinen Lauf auslassen."""
    clock, runs, written = [0.0], [], []

    def pause(seconds):
        runs.append(seconds)
        clock[0] += seconds
        if len(runs) == 3:
            raise SystemExit(0)

    def write(*_):
        written.append(len(runs))
        clock[0] += 1800

    monkeypatch.setattr(cli, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=pause))
    monkeypatch.setattr(cli, "_write_downloads", write)
    command("follow", "--server", diff_server.url, "--interval", 3600, "--downloads-every", 1)
    assert written == [0, 1, 2]
    assert runs == [1800, 1800, 1800]


def test_update_needs_an_import(conn, command):
    assert "Zuerst `parkraum import`" in command("update")[1]
