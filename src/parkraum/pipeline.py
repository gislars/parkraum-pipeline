"""Arbeitet die Warteschlange ab: Kacheln berechnen, prüfen und veröffentlichen."""

import hashlib
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from threading import Lock
from time import perf_counter

import psycopg
from psycopg import sql

from parkraum import tile_version
from parkraum.config import GENERAL_KEYS, Parameters
from parkraum.database import (
    LOCK_RESULT,
    SQL_DIR,
    Connection,
    connect,
    enqueue_all,
    execute,
    has_raw_data,
    lock,
    require_raw_data,
    result_outdated,
    setting_changed,
    setup,
)
from parkraum.errors import ParkraumError

BATCH_SIZE = 100
KEEP_RUNS = "90 days"
STATISTICS = "statistics.sql"
STREETS = "street.sql"
NETWORK = "network"
STAMP = "stamp.sql"
FOLLOW = "follow.sql"
MONITOR = "monitor_role.sql"
ISSUES = ("issue_table.sql", "issue_record.sql")
# Lage der Knoten im Bestand, ohne Einfluss auf das Ergebnis
EXTENT = ("extent_table.sql", "extent_record.sql")
EXTENT_PAUSE = "20 hours"  # Zählen liest alle Knoten, einmal am Tag genügt
# Verlauf der Erfassung, ohne Einfluss auf das Ergebnis
HISTORY = ("history.sql", "history_present.sql", "history_table.sql", "history_thin.sql")

# Speicher oder Platte voll, Eingriff von außen, Fehler im Dateisystem (Klassen von SQLSTATE):
# Daran ist keine Kachel schuld.
TEMPORARY = ("53", "57", "58")

Cells = list[tuple[int, int]]
Tile = tuple[int, int, int]  # Zoom, x, y


@dataclass
class Result:
    """Was ein Lauf erledigt hat. Mehrere Prozesse melden in dasselbe Objekt."""

    cells: int = 0
    stages: dict[str, float] = field(default_factory=dict)
    failures: dict[tuple[int, int], str] = field(default_factory=dict)
    run_id: int | None = None
    tiles: set[Tile] = field(default_factory=set)  # geänderte Kacheln der Karte

    def add(self, other: "Result") -> None:
        """Zählt ein Teilergebnis hinzu."""
        self.cells += other.cells
        self.failures.update(other.failures)
        for stage, seconds in other.stages.items():
            self.add_time(stage, seconds)

    def add_time(self, stage: str, seconds: float) -> None:
        """Zählt Rechenzeit einer Stufe hinzu."""
        self.stages[stage] = self.stages.get(stage, 0) + seconds


def process(  # noqa: PLR0913 - Schalter der Kommandozeile
    conn: Connection,
    parameters: Parameters,
    *,
    jobs: int = 1,
    everything: bool = False,
    retry: bool = False,
    report: Callable[[Result], None] = lambda result: None,
) -> Result:
    """Berechnet alle wartenden Kacheln, auf Wunsch alle bekannten oder gescheiterten.

    Jeder Stapel Kacheln ist eine Transaktion. Scheitert eine Kachel, bleibt dort
    das alte Ergebnis stehen, und die übrigen laufen weiter.
    """
    renewed = setup(conn)
    if result_outdated(conn):
        # Erst prüfen, dann leeren: Ohne passenden Bestand bliebe die Karte leer.
        busy = "Gerade läuft ein Import oder eine Berechnung. Bitte danach erneut versuchen."
        with lock(conn, LOCK_RESULT, busy):
            require_raw_data(conn)
            renewed = setup(conn, renew_result=True)
    if renewed:
        tile_version.renew()
    tile_version.prepare()
    busy = "Gerade läuft ein Import. Bitte danach erneut versuchen."
    with lock(conn, LOCK_RESULT, busy, shared=True):
        require_raw_data(conn)
        if conn.execute("select 1 from meta.region limit 1").fetchone() is None:
            raise ParkraumError(
                "Noch keine Region. Zum Beispiel: parkraum region add berlin --relation 62422"
            )
        enqueue_changes(conn, parameters)
        if everything or setting_changed(conn, "rules", _fingerprint(parameters)):
            enqueue_all(conn)
        if retry:
            conn.execute(
                "update meta.cell set queued_at = clock_timestamp() where error is not null"
            )
        result = Result()
        if (
            conn.execute("select 1 from meta.cell where queued_at is not null limit 1").fetchone()
            is None
        ):
            execute(conn, SQL_DIR / STAMP)
            return result
        result.run_id = _start_run(conn)
        try:
            _run_jobs(parameters, jobs, result, report)
        except Exception as error:
            # Bei voller Platte scheitert auch das, der eigentliche Fehler ist wichtiger.
            with suppress(psycopg.Error):
                _finish_run(conn, result, str(error))
            raise
        _finish_run(conn, result, "\n".join(result.failures.values()) or None)
        execute(conn, SQL_DIR / STAMP)
        return result


def record_issues(conn: Connection) -> None:
    """Hält neue und erledigte Hinweise seit dem letzten Lauf fest (ADR 0041)."""
    with conn.transaction():
        # Alle Abfragen sehen denselben Stand, auch wenn nebenher Kacheln fertig werden.
        conn.execute("set transaction isolation level repeatable read")
        conn.execute("set local search_path to pg_temp, public")
        execute(conn, SQL_DIR / "issue_record.sql")
    conn.execute("discard temp")


def record_extent(conn: Connection) -> None:
    """Zählt einmal am Tag, wie viele Knoten außerhalb der Regionen liegen (ADR 0041)."""
    setup(conn)
    if (
        not has_raw_data(conn)
        or conn.execute("select 1 from meta.region limit 1").fetchone() is None
    ):
        return
    row = conn.execute(
        "select md5(concat((select value from osm.osm2pgsql_properties"
        " where property = 'import_timestamp'),"
        " (select string_agg(concat(name, extract(epoch from created_at)), ',' order by name)"
        " from meta.region)))"
    ).fetchone()
    assert row is not None  # noqa: S101 - ohne FROM kommt immer eine Zeile
    recent = conn.execute(
        "select 1 from meta.raw_extent where basis = %s and measured_at > now() - %s::interval",
        (row[0], EXTENT_PAUSE),
    ).fetchone()
    if recent is None:
        with conn.transaction():
            conn.execute("select set_config('parkraum.basis', %s, true)", row)
            execute(conn, SQL_DIR / "extent_record.sql")


def enqueue_changes(conn: Connection, parameters: Parameters) -> None:
    """Übernimmt die von osm2pgsql gemeldeten Änderungen in die Warteschlange."""
    with conn.transaction():
        conn.execute("set local search_path to pg_temp, public")
        _load_parameters(conn, parameters, srid=0)
        execute(conn, SQL_DIR / "queue" / "enqueue_changes.sql")
    conn.execute("discard temp")


def refresh_statistics(conn: Connection, parameters: Parameters) -> None:
    """Berechnet Kennzahlen und Straßenverzeichnis aus dem veröffentlichten Ergebnis neu."""
    if conn.execute("select to_regclass('core.statistics')").fetchone() == (None,):
        raise ParkraumError(
            "Es gibt noch kein Ergebnis dieser Version. Zuerst `parkraum process` ausführen."
        )
    busy = "Gerade läuft ein Import. Bitte danach erneut versuchen."
    with lock(conn, LOCK_RESULT, busy, shared=True):
        require_raw_data(conn)
        with conn.transaction():
            conn.execute("set local search_path to pg_temp, public")
            _load_parameters(conn, parameters, srid=0)
            execute(conn, SQL_DIR / STATISTICS)
            execute(conn, SQL_DIR / STREETS)
        tile_version.mark_statistics()
        conn.execute("discard temp")


def refresh_network(conn: Connection, parameters: Parameters) -> None:
    """Berechnet das Straßennetz jeder Region aus dem veröffentlichten Ergebnis neu (ADR 0037)."""
    if conn.execute("select to_regclass('core.street_section')").fetchone() == (None,):
        raise ParkraumError(
            "Es gibt noch kein Ergebnis dieser Version. Zuerst `parkraum process` ausführen."
        )
    busy = "Gerade läuft ein Import. Bitte danach erneut versuchen."
    with lock(conn, LOCK_RESULT, busy, shared=True):
        require_raw_data(conn)
        found = conn.execute(
            "select r.name, meta.utm_srid(meta.cell_x(m.geom), meta.cell_y(m.geom))"
            " from meta.region as r cross join lateral st_centroid(r.geom) as m (geom)"
            " order by r.name"
        ).fetchall()
        for region, srid in found:
            # Je Region eine Transaktion: Leser sehen den alten oder den neuen Stand.
            with conn.transaction():
                conn.execute("set local search_path to pg_temp, public")
                conn.execute("create table target_region as select %s::text as name", (region,))
                _load_parameters(conn, parameters, srid)
                _compute_network(conn, region)
                tiles = execute(conn, SQL_DIR / "map_tiles.sql").fetchall()
            tile_version.mark(tiles)
            conn.execute("discard temp")


def _compute_network(conn: Connection, region: str) -> None:
    for path in sorted((SQL_DIR / NETWORK).glob("*.sql")):
        cursor = execute(conn, path)
        if path.stem.endswith("_check") and (failures := cursor.fetchall()):
            names = ", ".join(str(row[0]) for row in failures)
            raise ParkraumError(f"Straßennetz der Region {region} nicht veröffentlicht: {names}")


def _run_jobs(
    parameters: Parameters, jobs: int, result: Result, report: Callable[[Result], None]
) -> None:
    guard = Lock()

    def work() -> None:
        with connect() as conn:
            while cells := _next_cells(conn):
                done = _process_cells(conn, parameters, cells)
                with guard:
                    result.add(done)
                    report(result)

    with ThreadPoolExecutor(jobs) as executor:
        for future in [executor.submit(work) for _ in range(jobs)]:
            future.result()


def _next_cells(conn: Connection) -> Cells:
    """Die nächsten Kacheln einer UTM-Zone, Änderungen vor neuen Regionen."""
    return conn.execute(
        """
        with first as (
            select meta.utm_srid(x, y) as srid, priority from meta.cell
            where queued_at is not null order by priority, queued_at limit 1
            for update skip locked
        )
        select c.x, c.y from meta.cell as c inner join first as f
            on meta.utm_srid(c.x, c.y) = f.srid and c.priority = f.priority
        where c.queued_at is not null
        order by c.x / 8, c.y / 8, c.x, c.y limit %s for update of c skip locked
        """,
        (BATCH_SIZE,),
    ).fetchall()


def _process_cells(conn: Connection, parameters: Parameters, cells: Cells) -> Result:
    result = Result()
    try:
        with conn.transaction():
            conn.execute("set local search_path to pg_temp, public")
            srid = _claim(conn, cells)
            if srid is not None:
                _compute(conn, parameters, srid, result)
    except psycopg.errors.DeadlockDetected:
        return Result()  # Die Kacheln warten noch und kommen gleich wieder dran.
    except (psycopg.Error, ParkraumError) as error:
        if conn.closed:
            raise ParkraumError(f"Verbindung zur Datenbank verloren: {error}") from error
        if len(cells) == 1:
            if _is_temporary(error):
                raise ParkraumError(
                    f"Störung der Datenbank, die offenen Kacheln warten weiter: {error}"
                ) from error
            return _give_up(conn, cells[0], str(error))
        # Den Stapel halbieren, bis die fehlerhafte Kachel allein ist.
        middle = len(cells) // 2
        combined = Result()
        for part in (cells[:middle], cells[middle:]):
            combined.add(_process_cells(conn, parameters, part))
        return combined
    # Sofort, denn scheitert der Rest des Stapels, ist dieser Teil trotzdem veröffentlicht.
    tile_version.mark(result.tiles)
    conn.execute("discard temp")
    return result


def _is_temporary(error: Exception) -> bool:
    """Ob die Datenbank gestört war. Fehler einer Stufe stecken in einem ParkraumError."""
    cause = error if isinstance(error, psycopg.Error) else error.__cause__
    return isinstance(cause, psycopg.Error) and (cause.sqlstate or "").startswith(TEMPORARY)


def _claim(conn: Connection, cells: Cells) -> int | None:
    """Sperrt die Kacheln, die noch warten, und legt sie in der Tabelle `cell` ab."""
    conn.execute(
        """
        create table cell as
        select c.x, c.y from meta.cell as c
        inner join unnest(%s::integer[], %s::integer[]) as wanted (x, y)
            on c.x = wanted.x and c.y = wanted.y
        where c.queued_at is not null order by c.x, c.y for update of c skip locked
        """,
        ([x for x, _ in cells], [y for _, y in cells]),
    )
    row = conn.execute("select meta.utm_srid(x, y) from cell limit 1").fetchone()
    return int(row[0]) if row else None


def _compute(conn: Connection, parameters: Parameters, srid: int, result: Result) -> None:
    conn.execute("analyze cell")
    _load_parameters(conn, parameters, srid)
    for path in sorted((SQL_DIR / "stages").glob("*.sql")):
        started = perf_counter()
        try:
            execute(conn, path)
        except psycopg.errors.DeadlockDetected:
            raise
        except psycopg.Error as error:
            raise ParkraumError(f"Stufe {path.stem} ist fehlgeschlagen: {error}") from error
        result.add_time(path.stem, perf_counter() - started)
    started = perf_counter()
    _check(conn)
    execute(conn, SQL_DIR / "publish.sql")
    result.add_time("publish", perf_counter() - started)
    started = perf_counter()
    execute(conn, SQL_DIR / "changed_tiles.sql")
    result.tiles.update(execute(conn, SQL_DIR / "map_tiles.sql").fetchall())
    result.add_time("changed_tiles", perf_counter() - started)
    row = conn.execute("select count(*) from cell").fetchone()
    result.cells = row[0] if row else 0


def _give_up(conn: Connection, cell: tuple[int, int], message: str) -> Result:
    conn.execute(
        "update meta.cell set queued_at = null, error = %s where x = %s and y = %s",
        (message, *cell),
    )
    return Result(failures={cell: f"Kachel 15/{cell[0]}/{cell[1]}: {message}"})


def _check(conn: Connection) -> None:
    """Bricht vor dem Veröffentlichen ab, wenn eine Prüfung Zeilen liefert."""
    failures = []
    for path in sorted((SQL_DIR / "checks").glob("*.sql")):
        rows = execute(conn, path).fetchall()
        if rows:
            examples = ", ".join(str(row[0]) for row in rows[:5])
            failures.append(f"{path.stem}: {len(rows)} Treffer, z. B. {examples}")
    if failures:
        raise ParkraumError("Prüfung nicht bestanden: " + "; ".join(failures))


def _load_parameters(conn: Connection, parameters: Parameters, srid: int) -> None:
    execute(conn, SQL_DIR / "parameters.sql")
    with conn.cursor() as cursor:
        # Mit Namen, damit die Reihenfolge in config.py und parameters.sql egal ist.
        names = [*GENERAL_KEYS, "srid"]
        cursor.execute(
            sql.SQL("insert into param ({}) values ({})").format(
                sql.SQL(", ").join(map(sql.Identifier, names)),
                sql.SQL(", ").join([sql.Placeholder()] * len(names)),
            ),
            (*parameters.general, srid),
        )
        cursor.executemany(
            "insert into param_road_width values (%s, %s)", parameters.road_widths.items()
        )
        cursor.executemany(
            "insert into param_vehicle (orientation, spacing_m, footprint_m, angle_deg, depth_m)"
            " values (%s, %s, %s, %s, %s)",
            [(name, *values) for name, values in parameters.vehicles.items()],
        )
        cursor.executemany(
            "insert into param_crossing values (%s, %s)", parameters.crossing_radii.items()
        )
        cursor.executemany(
            "insert into param_obstacle values (%s, %s)", parameters.obstacle_radii.items()
        )
        cursor.executemany(
            "insert into param_strip_width values (%s, %s)", parameters.strip_widths.items()
        )
        cursor.executemany(
            "insert into param_carriageway_share values (%s, %s)",
            parameters.carriageway_shares.items(),
        )
        cursor.executemany(
            "insert into param_lot_space values (%s, %s)", parameters.lot_spaces.items()
        )
        cursor.executemany(
            "insert into param_disabled_space values (%s, %s)", parameters.disabled_spaces.items()
        )
        cursor.executemany(
            "insert into param_area_space values (%s, %s)", parameters.area_spaces.items()
        )
    # Ohne Statistik rechnet PostgreSQL mit Hunderten Zeilen und plant falsch.
    conn.execute("analyze param")


def _fingerprint(parameters: Parameters) -> str:
    """Ändert sich eine Regel oder ein Parameter, muss alles neu berechnet werden."""
    rules = {name: value for name, value in asdict(parameters).items() if name != "history"}
    digest = hashlib.sha256(json.dumps(rules, sort_keys=True).encode())
    paths = set(SQL_DIR.rglob("*.sql")) - {
        SQL_DIR / name
        for name in (
            "core.sql",
            STATISTICS,
            STREETS,
            STAMP,
            FOLLOW,
            MONITOR,
            *ISSUES,
            *EXTENT,
            *HISTORY,
        )
    }
    paths -= set((SQL_DIR / NETWORK).glob("*.sql"))
    for path in sorted(paths):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _start_run(conn: Connection) -> int:
    conn.execute("delete from meta.run where started_at < now() - %s::interval", (KEEP_RUNS,))
    row = conn.execute("insert into meta.run default values returning id").fetchone()
    assert row is not None  # noqa: S101 - RETURNING liefert immer eine Zeile
    return int(row[0])


def _finish_run(conn: Connection, result: Result, message: str | None) -> None:
    if conn.closed:
        return
    conn.execute(
        "update meta.run set finished_at = clock_timestamp(), status = %s, cells = %s,"
        " message = %s where id = %s",
        ("failed" if message else "published", result.cells, message, result.run_id),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            "insert into meta.run_stage (run_id, stage, seconds) values (%s, %s, %s)",
            [(result.run_id, stage, seconds) for stage, seconds in result.stages.items()],
        )
