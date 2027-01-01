"""Verbindung zur Datenbank, Sperren und die mitgelieferten SQL-Dateien."""

import hashlib
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import sleep
from typing import Any

import psycopg
from psycopg import sql

from parkraum.errors import ParkraumError

SQL_DIR = Path(__file__).parent / "sql"

# Beliebige, aber feste Nummern für die Sperren in der Datenbank.
LOCK_SETUP = 7_275_000
LOCK_RAW_DATA = 7_275_001  # nur ein Import oder Update zugleich
LOCK_RESULT = 7_275_002  # Berechnungen teilen sie, ein Import braucht sie allein

# Das Erneuern der Ergebnistabellen braucht sie für sich allein. Solange es wartet, warten alle
# neuen Leser dahinter. Deshalb nur kurz warten, Leser vorlassen und es erneut versuchen.
RENEW_LOCK_TIMEOUT = "2s"
RENEW_PAUSE_SECONDS = 3
RENEW_ATTEMPTS = 20

# Rollen für Kartendienste und Prüfdienst, die Passwörter kommen aus compose.yaml.
LOGINS = {"parkraum_reader": "READER_PASSWORD", "parkraum_monitor": "MONITOR_PASSWORD"}

Connection = psycopg.Connection[tuple[Any, ...]]


def connect() -> Connection:
    """Verbindet über die üblichen PG*-Umgebungsvariablen."""
    try:
        return psycopg.connect(autocommit=True)
    except psycopg.OperationalError as error:
        raise ParkraumError(
            f"Keine Verbindung zur Datenbank. Läuft sie (`make up`)?\n{error}"
        ) from error


def is_set_up(conn: Connection) -> bool:
    """Ob es Steuerung und Ergebnistabellen gibt. Für Abfragen, sie legen nichts an."""
    row = conn.execute(
        "select to_regclass('meta.region') is not null and to_regclass('core.segment') is not null"
    ).fetchone()
    return row == (True,)


def setup(conn: Connection, *, renew_result: bool = False) -> bool:
    """Legt Steuerung und Ergebnistabellen an, falls sie fehlen.

    Sperrt dabei Tabellen, auch wenn es sie schon gibt, und wartet auf laufende Berechnungen.
    Reine Abfragen nehmen deshalb `is_set_up`.

    Haben sich die Ergebnistabellen geändert, werden sie nur mit `renew_result`
    geleert und neu angelegt, damit das nicht bei einer Abfrage passiert. Meldet, ob das
    geschehen ist.
    """
    for attempt in range(1, RENEW_ATTEMPTS + 1):
        try:
            return _setup(conn, renew_result=renew_result)
        except (psycopg.errors.LockNotAvailable, psycopg.errors.DeadlockDetected) as error:
            if attempt == RENEW_ATTEMPTS:
                raise ParkraumError(
                    "Karte, API oder ein Export lesen gerade das Ergebnis, es lässt sich nicht"
                    " erneuern. Es bleibt stehen, bitte später erneut versuchen."
                ) from error
            sleep(RENEW_PAUSE_SECONDS)
    return False


def _setup(conn: Connection, *, renew_result: bool) -> bool:
    with conn.transaction():
        conn.execute("select pg_advisory_xact_lock(%s)", (LOCK_SETUP,))
        execute(conn, SQL_DIR / "setup.sql")
        execute(conn, SQL_DIR / "follow.sql")
        execute(conn, SQL_DIR / "history_table.sql")
        execute(conn, SQL_DIR / "issue_table.sql")
        execute(conn, SQL_DIR / "extent_table.sql")
        execute(conn, SQL_DIR / "monitor_role.sql")
        for role, variable in LOGINS.items():
            if password := os.environ.get(variable):
                conn.execute(
                    sql.SQL("alter role {} login password {}").format(
                        sql.Identifier(role), password
                    )
                )
        missing = conn.execute("select to_regclass('core.segment')").fetchone() == (None,)
        if (missing or renew_result) and (
            setting_changed(conn, "core", _core_version()) or missing
        ):
            conn.execute(
                sql.SQL("set local lock_timeout = {}").format(sql.Literal(RENEW_LOCK_TIMEOUT))
            )
            execute(conn, SQL_DIR / "core.sql")
            conn.execute("set local lock_timeout to default")
            execute(conn, SQL_DIR / "monitor_role.sql")  # Rechte am neuen Ergebnis
            enqueue_all(conn)
            return True
    return False


def result_outdated(conn: Connection) -> bool:
    """Ob die Ergebnistabellen aus einer anderen Version stammen."""
    row = conn.execute("select value from meta.setting where key = 'core'").fetchone()
    return row != (_core_version(),)


def _core_version() -> str:
    return hashlib.sha256((SQL_DIR / "core.sql").read_bytes()).hexdigest()


def enqueue_all(conn: Connection) -> None:
    """Stellt alle bekannten Kacheln in die Warteschlange, hinter laufende Änderungen."""
    conn.execute(
        "update meta.cell set queued_at = clock_timestamp(), priority = 1, error = null"
        " where queued_at is null"
    )


def setting_changed(conn: Connection, key: str, value: str) -> bool:
    """Speichert den Wert und meldet, ob er vorher anders war."""
    row = conn.execute(
        "insert into meta.setting values (%s, %s) on conflict (key)"
        " do update set value = excluded.value where setting.value != excluded.value returning 1",
        (key, value),
    ).fetchone()
    return row is not None


def style_version() -> str:
    """Kennung der Lua-Regeln, mit denen ein Bestand eingelesen wird."""
    digest = hashlib.sha256()
    for path in sorted((Path(__file__).parent / "lua").glob("*.lua")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def require_raw_data(conn: Connection) -> None:
    """Bricht ab, wenn der OSM-Bestand fehlt oder mit anderen Regeln eingelesen wurde."""
    if not has_raw_data(conn):
        raise ParkraumError("Es sind noch keine Daten da. Zuerst `parkraum import` ausführen.")
    row = conn.execute("select value from meta.setting where key = 'style'").fetchone()
    if row != (style_version(),):
        raise ParkraumError(
            "Der OSM-Bestand passt nicht mehr zu dieser Version."
            " Bitte `parkraum import` erneut ausführen, Regionen bleiben erhalten."
        )


def has_raw_data(conn: Connection) -> bool:
    """Ob schon eine OSM-Datei importiert wurde."""
    return conn.execute("select to_regclass('osm.expired')").fetchone() != (None,)


@contextmanager
def lock(conn: Connection, number: int, busy: str, *, shared: bool = False) -> Iterator[None]:
    """Hält eine Sperre oder bricht mit der Meldung `busy` ab."""
    suffix = "_shared" if shared else ""
    row = conn.execute(f"select pg_try_advisory_lock{suffix}(%s)", (number,)).fetchone()
    if row != (True,):
        raise ParkraumError(busy)
    try:
        yield
    finally:
        if not conn.closed:
            conn.execute(f"select pg_advisory_unlock{suffix}(%s)", (number,))


def execute(conn: Connection, path: Path) -> psycopg.Cursor[tuple[Any, ...]]:
    """Führt eine mitgelieferte SQL-Datei aus; es fließt keine Eingabe von außen ein."""
    return conn.execute(path.read_bytes())
