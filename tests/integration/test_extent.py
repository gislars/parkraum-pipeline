"""Lage der OSM-Knoten: was Änderungen außerhalb der Regionen mitbringen (ADR 0041)."""

import psycopg
import pytest

from parkraum import cli, metrics, pipeline, regions, tools

PLACES = "region_nodes, margin_nodes, outside_nodes"


@pytest.fixture
def stock(conn, osm, tmp_path):
    """Eine Straße in der Region, eine rund 3 km davor und eine rund 20 km weg."""
    for x in (0, 3_000, 20_000):
        osm.way((x, 0), (x + 100, 0))
    tools.import_osm(conn, osm.write(tmp_path / "test.osm"))
    lon, lat = osm.longitude, osm.latitude
    regions.add_bbox(conn, "test", f"{lon - 0.02},{lat - 0.02},{lon + 0.02},{lat + 0.02}")
    return conn


def rows(conn):
    return conn.execute(f"select {PLACES} from meta.raw_extent order by measured_at").fetchall()


def test_counts_nodes_by_distance(stock):
    pipeline.record_extent(stock)
    assert rows(stock) == [(2, 2, 2)]


def test_measures_once_a_day_and_compares_with_the_first(stock):
    pipeline.record_extent(stock)
    stock.execute(
        "insert into osm.planet_osm_nodes (id, lat, lon)"
        " select 900000 + n, 480000000, 110000000 from generate_series(1, 5) as n"
    )
    pipeline.record_extent(stock)
    assert len(rows(stock)) == 1
    stock.execute("update meta.raw_extent set measured_at = now() - interval '1 day'")
    pipeline.record_extent(stock)
    assert rows(stock) == [(2, 2, 2), (2, 2, 7)]
    text = metrics.collect()
    assert 'parkraum_raw_nodes{place="outside"} 7.0' in text
    assert 'parkraum_raw_nodes_added{place="outside"} 5.0' in text


def test_a_new_region_starts_a_new_comparison(stock):
    pipeline.record_extent(stock)
    regions.add_bbox(stock, "zweite", "10,47,12,49")
    pipeline.record_extent(stock)
    assert len(rows(stock)) == 2
    assert 'parkraum_raw_nodes_added{place="outside"} 0.0' in metrics.collect()


def test_without_data_or_regions_nothing_is_measured(conn, osm, tmp_path):
    pipeline.record_extent(conn)
    osm.way((0, 0), (100, 0))
    tools.import_osm(conn, osm.write(tmp_path / "test.osm"))
    pipeline.record_extent(conn)
    assert rows(conn) == []


def test_a_failed_measurement_is_only_reported(stock, monkeypatch, capsys):
    def fail(conn):
        raise psycopg.errors.QueryCanceled("zu langsam")

    monkeypatch.setattr(pipeline, "record_extent", fail)
    cli._record_extent(stock)
    assert "nicht gemessen: zu langsam" in capsys.readouterr().err
