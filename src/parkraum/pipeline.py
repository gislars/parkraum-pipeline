"""Führt die SQL-Stufen aus, prüft das Ergebnis und veröffentlicht es."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from typing import Any

import psycopg

from parkraum.config import Parameters
from parkraum.errors import ParkraumError

SQL_DIR = Path(__file__).parent / "sql"
LOCK_ID = 7_275_000  # beliebig, aber fest: verhindert zwei gleichzeitige Läufe

Connection = psycopg.Connection[tuple[Any, ...]]
Report = Callable[[str, float], None]


def connect() -> Connection:
    """Verbindet über die üblichen PG*-Umgebungsvariablen."""
    try:
        return psycopg.connect(autocommit=True)
    except psycopg.OperationalError as error:
        raise ParkraumError(
            f"Keine Verbindung zur Datenbank. Läuft sie (`make up`)?\n{error}"
        ) from error


def process(conn: Connection, parameters: Parameters, report: Report) -> int:
    """Berechnet alles neu und liefert die Nummer des Laufs.

    Gebaut wird im Schema `build`. Schlägt etwas fehl, bleibt das zuletzt
    veröffentlichte Ergebnis unverändert.
    """
    with _exclusive(conn):
        _execute(conn, SQL_DIR / "setup.sql")
        if conn.execute("select to_regclass('osm.road')").fetchone() == (None,):
            raise ParkraumError("Es sind noch keine Daten da. Zuerst `parkraum import` ausführen.")
        run_id = _start_run(conn)
        try:
            _build(conn, parameters, run_id, report)
            _check(conn)
            with conn.transaction():
                _execute(conn, SQL_DIR / "publish.sql")
        except Exception as error:
            _finish_run(conn, run_id, "failed", str(error))
            raise
        _finish_run(conn, run_id, "published", None)
        return run_id


def _build(conn: Connection, parameters: Parameters, run_id: int, report: Report) -> None:
    conn.execute("drop schema if exists build cascade")
    conn.execute("create schema build")
    conn.execute("set search_path to build, public")
    _load_parameters(conn, parameters)
    for path in sorted((SQL_DIR / "stages").glob("*.sql")):
        started = perf_counter()
        try:
            with conn.transaction():
                _execute(conn, path)
        except psycopg.Error as error:
            raise ParkraumError(f"Stufe {path.stem} ist fehlgeschlagen: {error}") from error
        seconds = perf_counter() - started
        conn.execute("insert into meta.run_stage values (%s, %s, %s)", (run_id, path.stem, seconds))
        report(path.stem, seconds)


def _load_parameters(conn: Connection, parameters: Parameters) -> None:
    _execute(conn, SQL_DIR / "parameters.sql")
    with conn.cursor() as cursor:
        cursor.execute("insert into param values (%s, %s, %s, %s, %s)", parameters.general)
        cursor.executemany(
            "insert into param_road_width values (%s, %s)", parameters.road_widths.items()
        )
        cursor.executemany(
            "insert into param_vehicle values (%s, %s, %s, %s)",
            [(name, *values) for name, values in parameters.vehicles.items()],
        )
        cursor.executemany(
            "insert into param_crossing values (%s, %s)", parameters.crossing_radii.items()
        )


def _check(conn: Connection) -> None:
    """Bricht vor dem Veröffentlichen ab, wenn eine Prüfung Zeilen liefert."""
    failures = []
    for path in sorted((SQL_DIR / "checks").glob("*.sql")):
        rows = _execute(conn, path).fetchall()
        if rows:
            examples = ", ".join(str(row[0]) for row in rows[:5])
            failures.append(f"{path.stem}: {len(rows)} Treffer, z. B. {examples}")
    if failures:
        raise ParkraumError(
            "Prüfung nicht bestanden, nichts veröffentlicht:\n  " + "\n  ".join(failures)
        )


@contextmanager
def _exclusive(conn: Connection) -> Iterator[None]:
    if conn.execute("select pg_try_advisory_lock(%s)", (LOCK_ID,)).fetchone() != (True,):
        raise ParkraumError("Es läuft bereits eine Verarbeitung.")
    try:
        yield
    finally:
        conn.execute("select pg_advisory_unlock(%s)", (LOCK_ID,))


def _start_run(conn: Connection) -> int:
    row = conn.execute("insert into meta.run default values returning id").fetchone()
    assert row is not None  # noqa: S101 - RETURNING liefert immer eine Zeile
    return int(row[0])


def _finish_run(conn: Connection, run_id: int, status: str, message: str | None) -> None:
    conn.execute(
        "update meta.run set finished_at = clock_timestamp(), status = %s, message = %s"
        " where id = %s",
        (status, message, run_id),
    )


def _execute(conn: Connection, path: Path) -> psycopg.Cursor[tuple[Any, ...]]:
    # Die Dateien gehören zum Paket, es fließt keine Eingabe von außen ein.
    return conn.execute(path.read_bytes())
