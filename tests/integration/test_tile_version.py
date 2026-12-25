"""Nur Kacheln mit geänderten Daten verlieren ihre Gültigkeit (ADR 0023)."""

import random

import pytest

from parkraum import regions, tools
from parkraum.config import load_parameters
from parkraum.pipeline import process, refresh_statistics
from tests.integration.test_updates import build_town, edit_town

LAYERS = (
    "api.segment",
    "api.space",
    "api.kerb_line",
    "api.parking_area",
    "api.parking_lot",
    "api.parking_entrance",
    "api.cutout",
    "processing.parking_segments",
    "processing.parking_segments_label",
    "processing.parking_spaces",
    "processing.parking_poly",
)


@pytest.fixture
def versions(monkeypatch, tmp_path):
    """Liefert die aktuelle Kennung jeder Kachel, dazu die für alle unter dem Schlüssel None."""
    monkeypatch.setenv("TILE_VERSION_DIR", str(tmp_path / "web"))
    monkeypatch.delenv("TILE_CATALOG_URL", raising=False)
    root = tmp_path / "web" / ".tile-version"

    def read():
        base = root / (root / "current").readlink()
        found = {
            tuple(map(int, path.relative_to(base).parts)): str(path.readlink())
            for path in base.glob("*/*/*")
        }
        statistics = base / "statistics"
        return {
            **found,
            None: base.name,
            "statistics": str(statistics.readlink()) if statistics.is_symlink() else None,
        }

    return read


def contents(query, zooms):
    """Inhalt aller Kacheln samt Rand, wie ihn der Kachelserver ausliefert."""
    found = {}
    for layer in LAYERS:
        for z, x, y, content in query(f"""
            with extent as (
                select st_transform(st_setsrid(st_extent(geom), 4326), 3857) as geom
                from core.kerb_line
            ), tile as (
                select z.z, x.x, y.y, st_transform(
                    st_tileenvelope(z.z, x.x, y.y, margin => 256 / 4096.0), 4326) as geom
                from unnest(array{list(zooms)}) as z (z)
                cross join extent as e
                cross join lateral (select 40075016.68557849 / 2 ^ z.z as size) as s
                cross join generate_series(
                    floor((st_xmin(e.geom) + 20037508.342789244) / s.size)::integer - 1,
                    floor((st_xmax(e.geom) + 20037508.342789244) / s.size)::integer + 1) as x (x)
                cross join generate_series(
                    floor((20037508.342789244 - st_ymax(e.geom)) / s.size)::integer - 1,
                    floor((20037508.342789244 - st_ymin(e.geom)) / s.size)::integer + 1) as y (y)
            )
            select t.z, t.x, t.y, md5(string_agg(l::text, '|' order by l::text))
            from tile as t inner join {layer} as l on l.geom && t.geom group by 1, 2, 3
        """):  # noqa: S608 - feste Namen
            found[layer, z, x, y] = content
    return found


@pytest.mark.parametrize("seed", [1, 2])
def test_changed_tiles_are_marked(conn, run, osm, diff_server, versions, seed):  # noqa: PLR0913, PLR0917
    rng = random.Random(seed)  # noqa: S311 - nur Testdaten
    streets, areas = build_town(osm, rng)
    query = run()
    zooms = (11, 13, 14, 15)
    for step in range(3):
        old_objects, old, before = osm.objects(), contents(query, zooms), versions()
        edit_town(osm, rng, streets, areas)
        if step == 1:
            osm.move((0, 300), (-900, 320))
        diff_server.publish(osm, old_objects)
        tools.update(conn, diff_server.url)
        assert process(conn, load_parameters()).failures == {}
        new, after = contents(query, zooms), versions()
        changed = {key[1:] for key in old | new if old.get(key) != new.get(key)}
        assert changed
        assert after[None] == before[None]
        assert {tile for tile in changed if after.get(tile) == before.get(tile)} == set()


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


def test_same_result_changes_nothing(conn, run, osm, versions):
    build_town(osm, random.Random(3))  # noqa: S311 - nur Testdaten
    run()
    before = versions()
    process(conn, load_parameters(), everything=True)
    assert versions() == before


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
