"""Messwerte für Prometheus, bereitgestellt vom Dienst monitor (ADR 0029).

`/metrics` liefert die Werte, `/targets` die Adressen, deren Antwortzeit Prometheus misst.
"""
# ruff: noqa: S608 - Die Abfragen setzen sich nur aus festen Texten zusammen.

import json
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import psycopg

from parkraum import system
from parkraum.database import Connection, connect
from parkraum.errors import ParkraumError

PORT = 9200
# Letzte Messung und die erste nach demselben Import mit denselben Regionen
EXTENT = """
with latest as (
    select * from meta.raw_extent order by measured_at desc limit 1
), earliest as (
    select e.* from meta.raw_extent as e inner join latest as l on e.basis = l.basis
    order by e.measured_at limit 1
)"""
TIMEOUT_SECONDS = 10
LOCK_SECONDS = 1  # ein Import sperrt Tabellen, dann fehlen nur deren Werte

# Mehr Tabellen und Abfragen machen die Diagramme nicht lesbarer, nur Prometheus größer.
LARGEST_TABLES = """
with largest as (
    select schemaname || '.' || relname as name, pg_total_relation_size(relid) as bytes, *
    from pg_stat_user_tables where schemaname !~ '^pg_' order by bytes desc nulls last limit 15
)"""
# Für Abfragen in `create table … as` kennt PostgreSQL nur den Text der ganzen Datei. Gleiche
# Anfänge zählen deshalb zusammen, sonst stünde dieselbe Datei mehrfach in der Liste.
TOP_STATEMENTS = """
with top as (
    select
        r.rolname as login,
        left(regexp_replace(s.query, '\\s+', ' ', 'g'), 150) as statement,
        sum(s.total_exec_time) / 1000 as seconds,
        sum(s.calls) as calls
    from meta.pg_stat_statements as s inner join pg_roles as r on s.userid = r.oid
    where s.dbid = (select oid from pg_database where datname = current_database())
        and s.queryid is not null
    group by login, statement order by seconds desc limit 15
)"""
SETTLE_SECONDS = 120  # so lange zeigt eine neue Kurve 0, Prometheus fragt alle 30 Sekunden ab
KNOWN_ISSUES = """
with known as (
    select distinct region, code from meta.issue_change
    where region = 'Alle' or region in (select name from meta.region)
)"""

# Name, Erklärung und Abfrage. Die letzte Spalte ist der Wert, alle davor sind Label.
QUERIES = [
    (
        "parkraum_data_timestamp_seconds",
        "Stand der OSM-Daten",
        "select extract(epoch from max(value)::timestamptz) from osm.osm2pgsql_properties"
        " where property in ('replication_timestamp', 'current_timestamp')",
    ),
    (
        "parkraum_follow_success_timestamp_seconds",
        "Ende des letzten erfolgreichen Durchgangs",
        "select extract(epoch from max(finished_at)) from meta.follow where error is null",
    ),
    (
        "parkraum_follow_duration_seconds",
        "Dauer des letzten Durchgangs",
        "select extract(epoch from finished_at - started_at) from meta.follow"
        " order by id desc limit 1",
    ),
    (
        "parkraum_run_stage_seconds",
        "Rechenzeit je Stufe im letzten Lauf",
        "select stage, seconds from meta.run_stage"
        " where run_id = (select max(run_id) from meta.run_stage) order by stage",
    ),
    (
        "parkraum_cells",
        "Kacheln nach Zustand",
        "select state, count(*) filter (where state = case when error is not null then 'failed'"
        " when queued_at is not null then 'waiting' else 'done' end)"
        " from meta.cell cross join unnest(array['done', 'failed', 'waiting']) as state"
        " group by state order by state",
    ),
    (
        "parkraum_database_bytes",
        "Größe der Datenbank",
        "select pg_database_size(current_database())",
    ),
    (
        "parkraum_database_connections",
        "Offene Verbindungen",
        "select count(*) from pg_stat_activity where backend_type = 'client backend'",
    ),
    (
        "parkraum_database_max_connections",
        "Erlaubte Verbindungen",
        "select current_setting('max_connections')::integer",
    ),
    (
        "parkraum_database_longest_query_seconds",
        "Dauer der längsten laufenden Abfrage",
        "select coalesce(max(extract(epoch from clock_timestamp() - query_start)), 0)"
        " from pg_stat_activity where state = 'active' and pid != pg_backend_pid()"
        " and backend_type = 'client backend'",
    ),
    (
        "parkraum_database_sessions",
        "Verbindungen nach Zustand",
        "select v.state, count(a.pid) from (values ('active'), ('idle'), ('idle in transaction'))"
        " as v (state) left join pg_stat_activity as a on a.state = v.state"
        " and a.backend_type = 'client backend' group by v.state order by v.state",
    ),
    (
        "parkraum_database_waiting_sessions",
        "Verbindungen, die auf eine Sperre warten",
        "select count(*) from pg_stat_activity where wait_event_type = 'Lock'",
    ),
    (
        "parkraum_database_longest_transaction_seconds",
        "Dauer der längsten offenen Transaktion",
        "select coalesce(max(extract(epoch from clock_timestamp() - xact_start)), 0)"
        " from pg_stat_activity where pid != pg_backend_pid() and backend_type = 'client backend'",
    ),
    (
        "parkraum_database_start_timestamp_seconds",
        "Start der Datenbank",
        "select extract(epoch from pg_postmaster_start_time())",
    ),
    (
        "parkraum_database_transactions_total",
        "Transaktionen nach Ausgang",
        "select v.* from pg_stat_database cross join lateral"
        " (values ('commit', xact_commit), ('rollback', xact_rollback)) as v (result, amount)"
        " where datname = current_database()",
    ),
    (
        "parkraum_database_blocks_total",
        "Gelesene Blöcke: aus dem Speicher von PostgreSQL oder vom Betriebssystem",
        "select v.* from pg_stat_database cross join lateral"
        " (values ('cache', blks_hit), ('disk', blks_read)) as v (source, amount)"
        " where datname = current_database()",
    ),
    (
        "parkraum_database_rows_total",
        "Geschriebene Zeilen",
        "select v.* from pg_stat_database cross join lateral (values ('insert', tup_inserted),"
        " ('update', tup_updated), ('delete', tup_deleted)) as v (operation, amount)"
        " where datname = current_database()",
    ),
    (
        "parkraum_database_temp_bytes_total",
        "Auf die Festplatte ausgelagerte Zwischenergebnisse",
        "select temp_bytes from pg_stat_database where datname = current_database()",
    ),
    (
        "parkraum_database_deadlocks_total",
        "Gegenseitig blockierte Transaktionen",
        "select deadlocks from pg_stat_database where datname = current_database()",
    ),
    (
        "parkraum_database_checkpoints_total",
        "Checkpoints nach Anlass",
        "select v.* from pg_stat_checkpointer cross join lateral"
        " (values ('timed', num_timed), ('requested', num_requested)) as v (reason, amount)",
    ),
    (
        "parkraum_database_wal_bytes_total",
        "Geschriebenes Transaktionsprotokoll",
        "select wal_bytes from pg_stat_wal",
    ),
    (
        "parkraum_table_bytes",
        "Größe der größten Tabellen mit Indizes",
        f"{LARGEST_TABLES} select name, bytes from largest order by bytes desc",
    ),
    (
        "parkraum_table_rows",
        "Geschätzte Zeilen der größten Tabellen, tote warten auf das Aufräumen",
        f"{LARGEST_TABLES} select l.name, v.* from largest as l cross join lateral"
        " (values ('live', l.n_live_tup), ('dead', l.n_dead_tup)) as v (state, amount)",
    ),
    (
        "parkraum_table_vacuum_timestamp_seconds",
        "Letztes Aufräumen der größten Tabellen",
        f"{LARGEST_TABLES} select name,"
        " extract(epoch from greatest(last_vacuum, last_autovacuum)) from largest",
    ),
    (
        "parkraum_statement_seconds_total",
        "Rechenzeit der aufwendigsten Abfragen",
        f"{TOP_STATEMENTS} select login, statement, seconds from top",
    ),
    (
        "parkraum_statement_calls_total",
        "Aufrufe der aufwendigsten Abfragen",
        f"{TOP_STATEMENTS} select login, statement, calls from top",
    ),
    (
        "parkraum_follow_succeeded",
        "1 = der letzte Durchgang lief ohne Fehler",
        "select (error is null)::integer from meta.follow order by id desc limit 1",
    ),
    (
        "parkraum_follow_failures",
        "Gescheiterte Durchgänge der letzten 7 Tage",
        "select count(*) from meta.follow"
        " where error is not null and started_at > now() - interval '7 days'",
    ),
    (
        "parkraum_follow_step_seconds",
        "Dauer je Schritt im letzten Durchgang",
        "select s.key as step, s.value::double precision from"
        " (select steps from meta.follow order by id desc limit 1) as f"
        " cross join lateral jsonb_each_text(f.steps) as s",
    ),
    (
        "parkraum_follow_cells",
        "Im letzten Durchgang berechnete Kacheln",
        "select cells from meta.follow order by id desc limit 1",
    ),
    (
        "parkraum_oldest_change_seconds",
        "So lange wartet die älteste Änderung aus OSM auf ihre Berechnung",
        "select coalesce(extract(epoch from now() - min(queued_at)), 0) from meta.cell"
        " where queued_at is not null and priority = 0",
    ),
    (
        "parkraum_raw_nodes",
        "Knoten im OSM-Bestand: in den Regionen, bis 5 km davor und weiter weg",
        f"{EXTENT} select v.* from latest as l cross join lateral (values"
        " ('region', l.region_nodes), ('margin', l.margin_nodes), ('outside', l.outside_nodes))"
        " as v (place, amount)",
    ),
    (
        "parkraum_raw_nodes_added",
        "Seit dem Import oder der letzten Änderung an den Regionen dazugekommene Knoten",
        f"{EXTENT} select v.* from latest as l cross join earliest as e cross join lateral"
        " (values ('region', l.region_nodes - e.region_nodes),"
        " ('margin', l.margin_nodes - e.margin_nodes),"
        " ('outside', l.outside_nodes - e.outside_nodes)) as v (place, amount)",
    ),
    (
        "parkraum_raw_bytes",
        "Größe der Knoten, Ways und Relationen von osm2pgsql mit Indizes",
        "select sum(pg_total_relation_size(relid)) from pg_stat_user_tables"
        " where schemaname = 'osm' and relname like 'planet_osm_%'",
    ),
    (
        "parkraum_region_capacity",
        "Stellplätze je Region: an der Straße und auf Parkplätzen",
        "select s.name as region, v.* from core.statistics as s cross join lateral"
        " (values ('street', s.capacity), ('lot', s.lot_capacity)) as v (place, amount)"
        " where s.id like 'region/%'",
    ),
    (
        "parkraum_region_coverage_ratio",
        "Anteil der Straßenseiten mit Angaben zum Parken",
        "select name as region, coverage_percent / 100 from core.statistics"
        " where id like 'region/%'",
    ),
    (
        "parkraum_issues",
        "Offene Hinweise für die Datenpflege",
        f"{KNOWN_ISSUES} select k.region, k.code, count(o.code) from known as k"
        " left join meta.issue_open as o on k.region = o.region and k.code = o.code"
        " group by k.region, k.code",
    ),
    (
        "parkraum_issue_changes_total",
        "Neue und erledigte Hinweise, durch OSM oder durch neue Regeln",
        # Neue Kurven beginnen mit 0: Prometheus sieht nur Anstiege, der erste ginge sonst verloren.
        f"{KNOWN_ISSUES} select k.region, k.code, v.change, u.cause, coalesce(sum(c.amount), 0)"
        " from known as k cross join (values ('new'), ('closed')) as v (change)"
        " cross join (values ('osm'), ('rules')) as u (cause)"
        " left join meta.issue_change as c on c.region = k.region and c.code = k.code"
        " and c.change = v.change and c.cause = u.cause"
        f" and c.recorded_at < now() - interval '{SETTLE_SECONDS} seconds'"
        " group by k.region, k.code, v.change, u.cause",
    ),
]

# Noch kein Import, eine ältere oder gesperrte Tabelle oder pg_stat_statements nicht geladen:
# Dann fehlt nur dieser Wert, alle anderen kommen trotzdem an.
NOT_AVAILABLE = (
    psycopg.errors.UndefinedTable,
    psycopg.errors.UndefinedColumn,
    psycopg.errors.InvalidSchemaName,
    psycopg.errors.InsufficientPrivilege,
    psycopg.errors.LockNotAvailable,
    psycopg.errors.QueryCanceled,
    psycopg.errors.ObjectNotInPrerequisiteState,
)

Page = Callable[[], str]
Sample = system.Sample

SYSTEM = {
    "parkraum_container_memory_bytes": "Arbeitsspeicher je Container",
    "parkraum_container_memory_limit_bytes": "Speichergrenze je Container",
    "parkraum_container_cpu_seconds_total": "Prozessorzeit je Container",
    "parkraum_network_bytes_total": "Übertragene Daten je Netzwerkkarte",
    "parkraum_server_updates": "Ausstehende Updates, alle und nur Sicherheit",
    "parkraum_server_reboot_required": "1 = der Server braucht einen Neustart",
    "parkraum_banned_addresses": "Gerade gesperrte Adressen je Regel von fail2ban",
    "parkraum_network_problems_total": "Fehlerhafte und verworfene Pakete je Netzwerkkarte",
    "parkraum_downloads_timestamp_seconds": "Letztes Schreiben der Downloads",
}


def collect() -> str:
    """Werte zu Datenbank, Containern und Netzwerk. Was es noch nicht gibt, fehlt."""
    parts = [
        render(name, SYSTEM[name], samples)
        for name, samples in {
            **system.containers(),
            **system.network(),
            **system.updates(),
            **system.bans(),
            **system.downloads(),
        }.items()
    ]
    is_up = False
    try:
        with connect() as conn:
            conn.execute(f"set statement_timeout = '{TIMEOUT_SECONDS}s'")
            conn.execute(f"set lock_timeout = '{LOCK_SECONDS}s'")
            is_up = True
            for name, description, query in QUERIES:
                parts.append(render(name, description, _samples(conn, query)))
    except (ParkraumError, psycopg.OperationalError):
        is_up = False
    parts.append(render("parkraum_database_up", "Datenbank antwortet", [({}, is_up)]))
    return "".join(parts)


def render(name: str, description: str, samples: list[Sample]) -> str:
    """Ein Messwert im Textformat von Prometheus."""
    kind = "counter" if name.endswith("_total") else "gauge"
    lines = [f"# HELP {name} {description}", f"# TYPE {name} {kind}"]
    for labels, value in samples:
        # JSON maskiert Anführungszeichen, Umbrüche und Backslashes wie Prometheus.
        text = ",".join(f"{key}={json.dumps(v, ensure_ascii=False)}" for key, v in labels.items())
        lines.append(f"{name}{{{text}}} {float(value)}")
    return "\n".join(lines) + "\n"


def serve(pages: dict[str, Page], port: int = PORT) -> ThreadingHTTPServer:
    """Startet den Dienst im Hintergrund. compose.yaml gibt ihn nicht nach außen frei."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            """Liefert eine der Seiten."""
            page = pages.get(self.path)
            body = page().encode() if page else b""
            self.send_response(200 if page else 404)
            is_json = body.startswith(b"[")
            self.send_header("Content-Type", "application/json" if is_json else "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            """Kein Protokoll je Abfrage."""

    server = ThreadingHTTPServer(("", port), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    return server


def _samples(conn: Connection, query: str) -> list[Sample]:
    try:
        cursor = conn.execute(query)
    except NOT_AVAILABLE:
        return []
    names = [column.name for column in cursor.description or []][:-1]
    return [
        (dict(zip(names, map(str, row[:-1]), strict=True)), row[-1])
        for row in cursor
        if row[-1] is not None
    ]
