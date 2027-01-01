"""Verlauf der Hinweise: neue und erledigte zwischen zwei Läufen (ADR 0041)."""

import pytest

from parkraum import metrics, pipeline
from tests.integration.conftest import calculate


@pytest.fixture
def issues(conn, osm, tmp_path):
    """Zwei Straßen, bei einer fehlt die Ausrichtung: ein Hinweis je Seite."""
    osm.way((0, 0), (100, 0), parking__both="lane")
    osm.way((0, 500), (100, 500), parking__both="lane", parking__both__orientation="parallel")
    calculate(conn, osm.write(tmp_path / "test.osm"))
    pipeline.record_issues(conn)
    return conn


def changes(conn, region="Alle"):
    return conn.execute(
        "select change, cause, sum(amount)::integer from meta.issue_change where region = %s"
        " group by change, cause order by change, cause",
        (region,),
    ).fetchall()


def count(conn, table="meta.issue_open where region = 'Alle'"):
    return conn.execute(f"select count(*) from {table}").fetchone()[0]


def test_first_record_is_no_change_in_osm(issues):
    found = count(issues)
    assert found == count(issues, "core.tag_issue") > 0
    assert changes(issues) == changes(issues, "test") == [("new", "rules", found)]
    pipeline.record_issues(issues)
    assert changes(issues) == [("new", "rules", found)]


def test_closed_and_new_issues_come_from_osm(issues):
    found = count(issues)
    issues.execute("create table meta.kept as select * from core.tag_issue")
    issues.execute("delete from core.tag_issue")
    pipeline.record_issues(issues)
    assert changes(issues) == [("closed", "osm", found), ("new", "rules", found)]
    assert count(issues) == 0
    issues.execute("insert into core.tag_issue select * from meta.kept")
    pipeline.record_issues(issues)
    assert changes(issues) == [
        ("closed", "osm", found),
        ("new", "osm", found),
        ("new", "rules", found),
    ]


@pytest.mark.parametrize("state", ["queued_at = now()", "error = 'x'"])
def test_unfinished_cells_change_nothing(issues, state):
    before, found = changes(issues), count(issues)
    issues.execute(f"update meta.cell set {state}")
    issues.execute("delete from core.tag_issue")
    pipeline.record_issues(issues)
    assert (changes(issues), count(issues)) == (before, found)


@pytest.mark.parametrize("state", ["queued_at = now()", "error = 'x'"])
def test_new_rules_count_separately_even_for_late_cells(issues, state):
    found = count(issues)
    issues.execute("update meta.setting set value = 'neu' where key = 'rules'")
    issues.execute(f"update meta.cell set {state}")
    pipeline.record_issues(issues)
    issues.execute("update meta.cell set queued_at = null, error = null")
    issues.execute("delete from core.tag_issue")
    pipeline.record_issues(issues)
    assert changes(issues) == [("closed", "rules", found), ("new", "rules", found)]


def test_new_series_start_at_zero(issues):
    labels = 'region="Alle",code="orientation_assumed",change="new",cause="rules"'
    line = f"parkraum_issue_changes_total{{{labels}}}"
    found = count(issues, "core.tag_issue where code = 'orientation_assumed'")
    assert f"{line} 0.0" in metrics.collect()
    issues.execute("update meta.issue_change set recorded_at = now() - interval '1 hour'")
    text = metrics.collect()
    assert f"{line} {float(found)}" in text
    assert f'parkraum_issues{{region="test",code="orientation_assumed"}} {float(found)}' in text


def test_process_survives_a_failed_record(issues, command):
    issues.execute("truncate meta.issue_open, meta.issue_change, meta.issue_cell")
    issues.execute("alter table meta.issue_change rename to issue_change_away")
    issues.execute("create view meta.issue_change as select * from meta.issue_change_away limit 1")
    code, output = command("process")
    assert (code, "Verlauf der Hinweise nicht gespeichert" in output) == (0, True)
    issues.execute("drop view meta.issue_change")
    issues.execute("alter table meta.issue_change_away rename to issue_change")
    assert command("process")[0] == 0
    assert count(issues) > 0


def test_statements_inside_create_table_are_measured(issues):
    """So rechnen alle Stufen. Passwörter aus `alter role` dürfen dagegen nie auftauchen."""
    issues.execute("create temporary table probe as select count(*) from core.segment as gemessen")
    issues.execute("alter role parkraum_reader password 'geheim-zur-probe'")
    texts = [text for (text,) in issues.execute("select query from meta.pg_stat_statements")]
    assert any("as gemessen" in text for text in texts)
    assert not any("geheim-zur-probe" in text for text in texts)
