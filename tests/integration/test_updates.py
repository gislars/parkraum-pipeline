"""Laufende Aktualisierung: Warteschlange, Diffs und Gleichheit mit dem Vollauf."""

import random

import pytest

from parkraum import cli, tools
from parkraum.config import load_parameters
from parkraum.pipeline import process

# Alle Ergebnisse mit gerundeten Maßen, in fester Reihenfolge.
SNAPSHOT = [
    "select id, status, orientation, width_m, round(length_m::numeric, 2),"
    " st_astext(st_snaptogrid(geom, 1e-6)) from core.kerb_line order by id",
    "select id, way_id, side, area_id, name, position, orientation, capacity, capacity_source,"
    " disabled, round(length_m::numeric, 2), st_astext(st_snaptogrid(geom, 1e-6))"
    " from core.segment order by id",
    "select id, segment_id, round(angle_deg::numeric, 1), st_astext(st_snaptogrid(geom, 1e-6))"
    " from core.space order by id",
    "select strip_id, reason, count(*), round(sum(st_area(geom::geography))::numeric, 0)"
    " from core.cutout group by 1, 2 order by 1, 2",
    "select osm_type, osm_id, side, code from core.tag_issue order by 1, 2, 3, 4",
]


def snapshot(query):
    return [query(sql) for sql in SNAPSHOT]


def build_town(osm, rng):
    """Straßenraster über mehrere Kacheln mit allem, was sich gegenseitig beeinflusst."""
    streets, areas = [], []
    for row in range(5):
        points = [(x * 150, row * 300) for x in range(11)]
        # Jede Straße besteht aus zwei Ways, damit Flächen über Grenzen reichen.
        streets += [osm.way(*points[:6], width="10"), osm.way(*points[5:], width="10")]
    for column in range(0, 11, 2):
        streets.append(osm.way(*[(column * 150, y * 300) for y in range(5)], width="8"))
    for street in streets:
        osm.tag(street, **parking(rng))
    for row in range(5):
        for x in (100, 700, 1100):
            areas.append(osm.area(x, row * 300 + 5, 90, 2, capacity="9"))
        osm.way((450, row * 300), (450, row * 300 + 40), highway="service")
        osm.node((1050, row * 300), highway="crossing", crossing="marked")
    return streets, areas


def parking(rng):
    return {
        "parking:left": rng.choice(["lane", "separate", "no"]),
        "parking:right": rng.choice(["lane", "half_on_kerb"]),
        "parking:right:orientation": rng.choice(["parallel", "diagonal", "perpendicular"]),
        "name": rng.choice(["A-Straße", "B-Straße"]),
    }


def edit_town(osm, rng, streets, areas):
    osm.tag(rng.choice(streets), **parking(rng))
    osm.tag(rng.choice(streets), width=rng.choice(["6", "12"]))
    osm.tag(rng.choice(areas), capacity=rng.choice(["4", "17"]))
    osm.delete(areas.pop(rng.randrange(len(areas))))
    osm.delete(streets.pop(rng.randrange(len(streets))))
    areas.append(osm.area(rng.randrange(1400), rng.randrange(5) * 300 + 5, 40, 2))
    osm.node((rng.randrange(1, 10) * 150, 600), highway="crossing", crossing="zebra")


@pytest.mark.parametrize(("seed", "batch_size"), [(1, 100), (2, 1)])
def test_updates_give_the_same_result_as_a_full_run(  # noqa: PLR0913, PLR0917
    conn, run, osm, diff_server, monkeypatch, seed, batch_size
):
    # Einzeln gerechnet zeigt sich, ob eine Kachel ihr Umfeld vollständig kennt.
    monkeypatch.setattr("parkraum.pipeline.BATCH_SIZE", batch_size)
    rng = random.Random(seed)  # noqa: S311 - nur Testdaten
    streets, areas = build_town(osm, rng)
    query = run()
    total = query("select count(*) from meta.cell")[0][0]
    assert total > 3
    for step in range(3):
        before = osm.objects()
        previous = snapshot(query)
        edit_town(osm, rng, streets, areas)
        if step == 1:
            # Verschiebt den Anfang von Straßen, auch in eine andere Kachel.
            osm.move((0, 300), (-900, 320))
        diff_server.publish(osm, before)
        tools.update(conn, diff_server.url)
        assert process(conn, load_parameters()).failures == {}
        updated = snapshot(query)
        assert updated != previous
        assert process(conn, load_parameters(), everything=True).failures == {}
        assert snapshot(query) == updated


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


def test_follow_continues_after_errors(run, osm, command, monkeypatch, diff_server):
    osm.way((0, 0), (100, 0), parking__both="lane")
    run()
    pauses = []

    def pause(seconds):
        pauses.append(seconds)
        if len(pauses) == 2:
            raise SystemExit(0)

    monkeypatch.setattr(cli.time, "sleep", pause)
    output = command("follow", "--server", "http://127.0.0.1:1", "--interval", "60")[1]
    assert output.count("nächster Versuch folgt") == 2
    assert all(0 <= seconds <= 60 for seconds in pauses)

    pauses.clear()
    output = command("follow", "--server", diff_server.url)[1]
    assert "Fehler" not in output


def test_update_needs_an_import(conn, command):
    assert "Zuerst `parkraum import`" in command("update")[1]
