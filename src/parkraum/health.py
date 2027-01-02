"""Prüft, ob Daten, Webserver und Festplatte in Ordnung sind, und meldet das nach außen (ADR 0026).

Die Schwellen betreffen den Betrieb, nicht das Ergebnis. In `parameters.toml` würde jede Änderung
alles neu berechnen.
"""

import json
import os
import shutil
import sys
import time
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

import psycopg
from psycopg.types.json import Jsonb

from parkraum import metrics
from parkraum.database import Connection, connect
from parkraum.errors import ParkraumError

GRACE_HOURS = 6  # Spielraum über den Takt hinaus, bis eine Verspätung als Problem gilt
MAX_DATA_HOURS = 72  # Geofabrik liefert täglich, üblich sind ein bis zwei Tage (ADR 0024)
DISK_HINT_PERCENT = 85
DISK_PROBLEM_PERCENT = 95
TIMEOUT_SECONDS = 10
PAUSE_SECONDS = 300
PATIENCE = 3  # so viele Prüfungen in Folge müssen scheitern, bevor die Meldung hinausgeht
KEEP_ROUNDS = "90 days"
# Daran erkennt der Webserver eigene Abfragen und zählt sie nicht als Besuch (metrics.js).
HEADERS = {"User-Agent": "parkraum-monitor"}

Tile = tuple[int, int, int]  # Zoom, x, y


class Level(Enum):
    """Wie ernst ein Befund ist. Nur Probleme werden nach außen gemeldet."""

    OK = "ok"
    HINT = "Hinweis"
    PROBLEM = "PROBLEM"


@dataclass(frozen=True)
class Finding:
    """Ein Befund. Der Text geht auch nach außen und enthält daher keine Fehlermeldungen."""

    name: str
    level: Level
    text: str

    def __str__(self) -> str:
        """Zeile für Ausgabe und Meldung."""
        return f"{self.level.value:<8} {self.name}: {self.text}"


@dataclass(frozen=True)
class Settings:
    """Was geprüft wird und wohin die Meldung geht."""

    follow_hours: float = 24
    downloads_hours: float = 24  # 0 = nie
    downloads: Path = Path("output/downloads")
    web_url: str = "http://localhost:8080"
    tiles_url: str = "http://localhost:7800"
    ping_url: str = ""
    public_url: str = ""
    prometheus_url: str = ""  # leer = keine Alarme aus Prometheus

    @classmethod
    def from_environment(cls) -> "Settings":
        """Liest die Einstellungen, die compose.yaml aus .env weiterreicht."""
        ping_url = os.environ.get("HEALTHCHECK_URL", "").rstrip("/")
        if ping_url and not ping_url.startswith(("https://", "http://")):
            raise ParkraumError("HEALTHCHECK_URL muss mit https:// oder http:// beginnen.")
        return cls(
            follow_hours=_number("FOLLOW_INTERVAL", cls.follow_hours * 3600) / 3600,
            downloads_hours=_number("DOWNLOADS_EVERY", cls.downloads_hours),
            web_url=os.environ.get("WEB_URL") or cls.web_url,
            tiles_url=os.environ.get("TILES_URL") or cls.tiles_url,
            ping_url=ping_url,
            public_url=os.environ.get("PUBLIC_URL", ""),
            prometheus_url=os.environ.get("PROMETHEUS_URL", "").rstrip("/"),
        )


def record_round(
    started_at: datetime, error: str | None, steps: dict[str, float], cells: int
) -> None:
    """Hält einen Durchgang von follow fest: Sekunden je Schritt und berechnete Kacheln."""
    # Ohne Datenbank geht das nicht. Dann fehlt der Erfolg, und genau das fällt der Prüfung auf.
    with suppress(ParkraumError, psycopg.Error), connect() as conn:
        conn.execute(
            "insert into meta.follow (started_at, error, steps, cells) values (%s, %s, %s, %s)",
            (started_at, error, Jsonb(steps), cells),
        )
        conn.execute(
            "delete from meta.follow where started_at < now() - %s::interval", (KEEP_ROUNDS,)
        )


def check(settings: Settings) -> list[Finding]:
    """Alle Befunde, auch die guten."""
    tile = None
    try:
        with connect() as conn:
            conn.execute(f"set statement_timeout = '{TIMEOUT_SECONDS}s'")
            findings = check_database(conn, settings)
            tile = _any_tile(conn)
    except (ParkraumError, psycopg.Error):
        findings = [Finding("Datenbank", Level.PROBLEM, "antwortet nicht")]
    return [
        *findings,
        *check_downloads(settings),
        *check_web(settings, tile),
        *check_disk(settings),
        *check_alerts(settings),
    ]


def check_database(conn: Connection, settings: Settings) -> list[Finding]:
    """Datenstand, Durchgänge und Warteschlange."""
    if not (_exists(conn, "meta.follow") and _exists(conn, "osm.osm2pgsql_properties")):
        return [Finding("Datenbank", Level.PROBLEM, "Noch kein Import")]
    limit = settings.follow_hours + GRACE_HOURS
    data = _hours(
        conn,
        "select max(value)::timestamptz from osm.osm2pgsql_properties"
        " where property in ('replication_timestamp', 'current_timestamp')",
    )
    # Neue Regionen (Priorität 1) dürfen lange warten, Änderungen aus OSM nicht.
    waiting = _hours(
        conn, "select min(queued_at) from meta.cell where queued_at is not null and priority = 0"
    )
    broken = conn.execute("select count(*) from meta.cell where error is not null").fetchone()
    count = broken[0] if broken else 0
    return [
        _check_rounds(conn, limit),
        Finding("OSM-Daten", _late(data, MAX_DATA_HOURS), _age(data)),
        Finding(
            "Warteschlange",
            Level.OK if waiting is None else _late(waiting, limit),
            "leer" if waiting is None else f"älteste Änderung wartet seit {_duration(waiting)}",
        ),
        Finding("Kacheln", Level.HINT if count else Level.OK, f"{count} gescheitert"),
    ]


def check_downloads(settings: Settings) -> list[Finding]:
    """Alter der Dateien zum Herunterladen."""
    if not settings.downloads_hours:
        return []
    try:
        written = (settings.downloads / "exports.json").stat().st_mtime
    except OSError:
        return [Finding("Downloads", Level.PROBLEM, "exports.json fehlt")]
    hours = (datetime.now(UTC).timestamp() - written) / 3600
    limit = max(settings.downloads_hours, settings.follow_hours) + GRACE_HOURS
    return [Finding("Downloads", _late(hours, limit), _age(hours))]


def pages(settings: Settings, tile: Tile | None) -> dict[str, str]:
    """Startseite und API über den Webserver, eine Kachel an seinem Speicher vorbei."""
    found = {
        "Startseite": f"{settings.web_url}/",
        "API": f"{settings.web_url}/api/collections/api.segment/items.json?limit=1",
    }
    if tile:
        # Der Webserver lieferte bei einem Ausfall des Kacheldienstes die gespeicherte Kachel.
        path = "/".join(map(str, tile))
        found["Kachel"] = f"{settings.tiles_url}/tiles/api.segment/{path}.pbf"
    return found


def targets(settings: Settings) -> str:
    """Adressen für Prometheus, mit der öffentlichen auch deren Zertifikat."""
    tile = None
    with suppress(ParkraumError, psycopg.Error), connect() as conn:
        tile = _any_tile(conn)
    found = pages(settings, tile)
    if settings.public_url.startswith("https://"):
        found["Öffentliche Adresse"] = settings.public_url
    return json.dumps([{"targets": [url], "labels": {"page": name}} for name, url in found.items()])


def check_web(settings: Settings, tile: Tile | None) -> list[Finding]:
    """Ob die Dienste antworten."""
    return [
        Finding(name, Level.OK, "antwortet")
        if _answers(Request(url, headers=HEADERS))  # noqa: S310 - Adressen aus compose.yaml
        else Finding(name, Level.PROBLEM, "antwortet nicht")
        for name, url in pages(settings, tile).items()
    ]


def check_disk(settings: Settings) -> list[Finding]:
    """Belegung der Festplatte, im Container die mit Docker und die mit den Downloads."""
    percents = []
    for path in (Path("/"), settings.downloads):
        with suppress(OSError):
            usage = shutil.disk_usage(path)
            percents.append(100 * usage.used / (usage.used + usage.free))
    percent = max(percents)
    level = Level.OK
    if percent > DISK_PROBLEM_PERCENT:
        level = Level.PROBLEM
    elif percent > DISK_HINT_PERCENT:
        level = Level.HINT
    return [Finding("Festplatte", level, f"{percent:.0f} % belegt")]


def check_alerts(settings: Settings) -> list[Finding]:
    """Alarme aus Prometheus, damit alles auf demselben Weg nach außen geht."""
    if not settings.prometheus_url:
        return []
    request = Request(f"{settings.prometheus_url}/api/v1/alerts")  # noqa: S310 - aus .env
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - aus .env
            alerts = json.load(response)["data"]["alerts"]
    except (OSError, HTTPException, ValueError, KeyError):
        return [Finding("Prometheus", Level.PROBLEM, "antwortet nicht")]
    firing = [alert["annotations"]["summary"] for alert in alerts if alert["state"] == "firing"]
    if not firing:
        return [Finding("Prometheus", Level.OK, "kein Alarm")]
    return [Finding("Prometheus", Level.PROBLEM, "; ".join(sorted(set(firing))))]


def watch(settings: Settings) -> None:
    """Prüft dauerhaft und meldet das Ergebnis, bis zum Abbruch."""
    if not settings.ping_url:
        print("HEALTHCHECK_URL ist nicht gesetzt: Probleme stehen nur in diesem Protokoll.")
    # Ohne Prüfung bleibt die Liste leer, die Werte aus der Datenbank gibt es trotzdem.
    findings: list[Finding] = []
    metrics.serve(
        {
            "/metrics": lambda: metrics.collect() + _render(findings),
            "/targets": lambda: targets(settings),
        }
    )
    failed = 0
    known: set[tuple[str, Level]] | None = None
    while True:
        findings = check(settings)
        problems = [finding for finding in findings if finding.level is Level.PROBLEM]
        failed = failed + 1 if problems else 0
        if settings.ping_url and (not problems or failed >= PATIENCE):
            _ping(settings.ping_url, problems)
        state = {(finding.name, finding.level) for finding in findings}
        if state != known:
            known = state
            print(f"{datetime.now():%Y-%m-%d %H:%M:%S}", *findings, sep="\n  ", flush=True)
        time.sleep(PAUSE_SECONDS)


def _render(findings: list[Finding]) -> str:
    values = {Level.OK: 0, Level.HINT: 1, Level.PROBLEM: 2}
    samples = [({"name": finding.name}, float(values[finding.level])) for finding in findings]
    return metrics.render("parkraum_check", "0 = ok, 1 = Hinweis, 2 = Problem", samples)


def _ping(url: str, problems: list[Finding]) -> None:
    """Meldet Erfolg oder Probleme im Aufbau von healthchecks.io."""
    body = "\n".join(map(str, problems)).encode()
    request = Request(f"{url}/fail" if problems else url, data=body)  # noqa: S310 - geprüft
    if not _answers(request):
        # Ohne Adresse: Wer sie kennt, kann falsche Meldungen schicken.
        print("Meldung nach außen gescheitert, nächster Versuch folgt.", file=sys.stderr)


def _answers(request: Request) -> bool:
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 - siehe Aufrufer
            response.read()
    except (OSError, HTTPException):
        return False
    return True


def _check_rounds(conn: Connection, limit: float) -> Finding:
    success = _hours(conn, "select max(finished_at) from meta.follow where error is null")
    last = conn.execute(
        "select error is not null from meta.follow order by id desc limit 1"
    ).fetchone()
    if success is None:
        return Finding("Aktualisierung", Level.PROBLEM, "noch kein erfolgreicher Durchgang")
    level, text = _late(success, limit), f"zuletzt erfolgreich vor {_duration(success)}"
    if last == (True,):
        level = Level.PROBLEM if level is Level.PROBLEM else Level.HINT
        text += ", danach gescheitert"
    return Finding("Aktualisierung", level, text)


def _any_tile(conn: Connection) -> Tile | None:
    if not _exists(conn, "meta.cell"):
        return None
    row = conn.execute(
        "select x, y from meta.cell where processed_at is not null order by x, y limit 1"
    ).fetchone()
    return (15, row[0], row[1]) if row else None


def _exists(conn: Connection, table: str) -> bool:
    return conn.execute("select to_regclass(%s)", (table,)).fetchone() != (None,)


def _hours(conn: Connection, query: str) -> float | None:
    """Stunden seit dem Zeitpunkt, den die Abfrage liefert."""
    row = conn.execute(
        f"select extract(epoch from clock_timestamp() - ({query})) / 3600"  # noqa: S608 - fester Text
    ).fetchone()
    return None if row is None or row[0] is None else float(row[0])


def _late(hours: float | None, limit: float) -> Level:
    return Level.PROBLEM if hours is None or hours > limit else Level.OK


def _age(hours: float | None) -> str:
    return "Alter unbekannt" if hours is None else f"{_duration(hours)} alt"


def _duration(hours: float) -> str:
    return f"{hours:.0f} h" if hours < 48 else f"{hours / 24:.0f} Tage"  # noqa: PLR2004


def _number(name: str, default: float) -> float:
    value = os.environ.get(name)
    try:
        return float(value) if value else default
    except ValueError as error:
        raise ParkraumError(f"{name} muss eine Zahl sein, nicht „{value}“.") from error
