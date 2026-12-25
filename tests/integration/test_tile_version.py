"""Nur Kacheln mit geänderten Daten verlieren ihre Gültigkeit (ADR 0023)."""

from parkraum import regions, tools
from parkraum.config import load_parameters
from parkraum.pipeline import process, refresh_statistics


def test_distant_tiles_stay_valid(conn, run, osm, diff_server, versions):
    osm.way((0, 0), (100, 0), width="10", parking__left="lane")
    street = osm.way((5000, 0), (5100, 0), width="10", parking__left="lane")
    run()
    before, old_objects = versions(), osm.objects()
    osm.tag(street, parking__left="no")
    diff_server.publish(osm, old_objects)
    tools.update(conn, diff_server.url)
    process(conn, load_parameters())
    after = versions()
    marked = {key for key in after if after[key] != before.get(key)}
    at_15 = [key for key in marked if key[0] == 15]
    assert 1 <= len(at_15) <= 2
    assert {key[0] for key in marked} == set(range(16))
    assert len([key for key in after if key and key[0] == 15]) > len(at_15)


def test_statistics_and_regions(conn, run, osm, versions):
    osm.way((0, 0), (100, 0), width="10", parking__left="lane")
    run()
    before = versions()
    refresh_statistics(conn, load_parameters())
    after = versions()
    assert {key for key in after if after[key] != before.get(key)} == {"statistics"}
    regions.remove(conn, "test")
    assert versions()[None] != before[None]


def test_new_tables_renew_everything(conn, run, osm, versions):
    osm.way((0, 0), (100, 0), width="10", parking__left="lane")
    run()
    before = versions()
    conn.execute("update meta.setting set value = 'alt' where key = 'core'")
    process(conn, load_parameters())
    assert versions()[None] != before[None]
