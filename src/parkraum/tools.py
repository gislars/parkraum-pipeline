"""Aufrufe der externen Programme osm2pgsql und ogr2ogr."""

import os
import subprocess
from pathlib import Path

from parkraum.errors import ParkraumError
from parkraum.pipeline import Connection

STYLE = Path(__file__).parent / "lua" / "style.lua"
EXPORT_LAYERS = ("segment", "space", "kerb_line")
EXPORT_DRIVERS = {"gpkg": "GPKG", "geojson": "GeoJSON"}


def import_osm(conn: Connection, source: Path) -> None:
    """Ersetzt die Rohdaten im Schema `osm` durch den Inhalt der Datei."""
    if not source.is_file():
        raise ParkraumError(f"OSM-Datei nicht gefunden: {source}")
    conn.execute("create extension if not exists postgis")
    conn.execute("create schema if not exists osm")
    # Abhängige Views entstehen beim nächsten `process` neu.
    if conn.execute("select to_regclass('api.tag_issue')").fetchone() != (None,):
        conn.execute("drop view api.tag_issue")
    _run(["osm2pgsql", "--create", "--output=flex", f"--style={STYLE}", str(source)])


def export(conn: Connection, target: Path, file_format: str) -> list[Path]:
    """Schreibt die Ausgabetabellen als Dateien in das Zielverzeichnis."""
    if file_format not in EXPORT_DRIVERS:
        raise ParkraumError(f"Unbekanntes Format {file_format}. Möglich: gpkg, geojson")
    if conn.execute("select to_regclass('api.segment')").fetchone() == (None,):
        raise ParkraumError("Es gibt noch kein Ergebnis. Zuerst `parkraum process` ausführen.")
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
                f"select * from api.{layer}",  # noqa: S608 - feste Liste EXPORT_LAYERS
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
