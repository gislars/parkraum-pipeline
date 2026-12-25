"""Messwerte für Prometheus, bereitgestellt vom Dienst monitor (ADR 0029).

`/metrics` liefert die Werte, `/targets` die Adressen, deren Antwortzeit Prometheus misst.
"""

import json
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import psycopg

from parkraum import system
from parkraum.database import Connection, connect
from parkraum.errors import ParkraumError

PORT = 9200
TIMEOUT_SECONDS = 10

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
]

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
        }.items()
    ]
    is_up = False
    try:
        with connect() as conn:
            conn.execute(f"set statement_timeout = '{TIMEOUT_SECONDS}s'")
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
    except (psycopg.errors.UndefinedTable, psycopg.errors.InvalidSchemaName):
        return []  # noch kein Import
    names = [column.name for column in cursor.description or []][:-1]
    return [
        (dict(zip(names, map(str, row[:-1]), strict=True)), row[-1])
        for row in cursor
        if row[-1] is not None
    ]
