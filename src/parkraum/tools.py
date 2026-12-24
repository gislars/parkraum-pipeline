"""Aufrufe der externen Programme osm2pgsql, osm2pgsql-replication und ogr2ogr."""

import os
import subprocess
from pathlib import Path

from parkraum.database import (
    LOCK_RAW_DATA,
    LOCK_RESULT,
    Connection,
    enqueue_all,
    lock,
    require_raw_data,
    setting_changed,
    setup,
    style_version,
)
from parkraum.errors import ParkraumError
from parkraum.regions import enqueue_missing

STYLE = Path(__file__).parent / "lua" / "style.lua"
OSM2PGSQL_OPTIONS = ["--slim", "--output=flex", f"--style={STYLE}", "--middle-schema=osm"]
EXPORT_LAYERS = ("segment", "space", "kerb_line", "parking_lot", "parking_entrance")
EXPORT_DRIVERS = {"gpkg": "GPKG", "geojson": "GeoJSON"}

_UPDATE_RUNNING = "Es läuft bereits ein Import oder Update."


def import_osm(conn: Connection, source: Path) -> None:
    """Ersetzt den OSM-Bestand durch die Datei. Regionen bleiben und warten auf Berechnung."""
    if not source.is_file():
        raise ParkraumError(f"OSM-Datei nicht gefunden: {source}")
    setup(conn)
    calculating = "Gerade wird gerechnet. Bitte danach erneut importieren."
    with (
        lock(conn, LOCK_RAW_DATA, _UPDATE_RUNNING),
        lock(conn, LOCK_RESULT, calculating),
    ):
        conn.execute("create schema if not exists osm")
        conn.execute("delete from meta.setting where key = 'replication'")
        _run(["osm2pgsql", "--create", *OSM2PGSQL_OPTIONS, str(source)])
        if conn.execute("select 1 from osm.road limit 1").fetchone() is None:
            raise ParkraumError(
                f"{source} enthält keine Straßen. Das bisherige Ergebnis bleibt bestehen."
            )
        with conn.transaction():
            conn.execute("truncate osm.expired")
            setting_changed(conn, "style", style_version())
            enqueue_missing(conn)
            enqueue_all(conn)


def update(conn: Connection, server: str) -> None:
    """Holt neue Änderungen vom Server und spielt sie in den Bestand ein."""
    setup(conn)
    require_raw_data(conn)
    replication = ["osm2pgsql-replication"]
    schema = ["--middle-schema", "osm"]
    with lock(conn, LOCK_RAW_DATA, _UPDATE_RUNNING):
        with conn.transaction():
            # Nur gespeichert, wenn die Einrichtung gelingt.
            if setting_changed(conn, "replication", server):
                _run([*replication, "init", *schema, "--server", server])
        options = [option for option in OSM2PGSQL_OPTIONS if not option.startswith("--middle")]
        _run([*replication, "update", *schema, "--", *options])


def export(
    conn: Connection, target: Path, file_format: str, region: str | None = None
) -> list[Path]:
    """Schreibt die Ausgabetabellen als Dateien, auf Wunsch nur für eine Region."""
    if file_format not in EXPORT_DRIVERS:
        raise ParkraumError(f"Unbekanntes Format {file_format}. Möglich: gpkg, geojson")
    if conn.execute("select to_regclass('api.segment')").fetchone() == (None,):
        raise ParkraumError("Es gibt noch kein Ergebnis. Zuerst `parkraum process` ausführen.")
    condition = ""
    if region is not None:
        if conn.execute("select 1 from meta.region where name = %s", (region,)).fetchone() is None:
            raise ParkraumError(f"Die Region {region} gibt es nicht.")
        # Der Name ist geprüft: Regionen bestehen nur aus a-z, 0-9, - und _.
        condition = (
            " where exists (select 1 from meta.region_part as p where p.region = "  # noqa: S608
            f"'{region}' and st_intersects(st_transform(p.geom, 4326), t.geom))"
        )
        target = target / region
    target.mkdir(parents=True, exist_ok=True)
    written = []
    for layer in EXPORT_LAYERS:
        path = target / f"{layer}.{file_format}"
        # Erst vollständig schreiben, dann ersetzen: keine halben Dateien.
        partial = target / f".{layer}.partial.{file_format}"
        partial.unlink(missing_ok=True)
        _run(
            [
                "ogr2ogr",
                "-f",
                EXPORT_DRIVERS[file_format],
                str(partial),
                f"PG:dbname={os.environ.get('PGDATABASE', 'postgres')}",
                "-sql",
                f"select t.* from api.{layer} as t{condition}",  # noqa: S608
                "-nln",
                layer,
            ]
        )
        partial.replace(path)
        written.append(path)
    return written


def _run(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True)
    except FileNotFoundError as error:
        raise ParkraumError(
            f"{command[0]} ist nicht installiert. Im Container ist es enthalten, siehe README."
        ) from error
    except subprocess.CalledProcessError as error:
        raise ParkraumError(f"{command[0]} ist fehlgeschlagen, Meldung siehe oben.") from error
