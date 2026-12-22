"""Kommandozeile der Parkraum-Pipeline."""

import sys
from pathlib import Path
from typing import Annotated

import typer

from parkraum import pipeline, tools
from parkraum.config import DEFAULT_PARAMETERS, load_parameters
from parkraum.errors import ParkraumError

app = typer.Typer(
    help="Berechnet Parkstreifen und Stellplätze aus OpenStreetMap-Daten.",
    no_args_is_help=True,
    add_completion=False,
)

ParametersOption = Annotated[
    Path, typer.Option("--parameters", help="Eigene Parameterdatei statt der mitgelieferten.")
]


@app.command("import")
def import_command(
    source: Annotated[Path, typer.Argument(help="OSM-Datei, z. B. data/berlin.osm.pbf")],
) -> None:
    """Rohdaten aus einer OSM-Datei laden (ersetzt vorhandene Rohdaten)."""
    with pipeline.connect() as conn:
        tools.import_osm(conn, source)
    typer.echo("Import fertig. Weiter mit: parkraum process")


@app.command()
def process(parameters: ParametersOption = DEFAULT_PARAMETERS) -> None:
    """Parkstreifen, Segmente und Stellplätze berechnen und veröffentlichen."""
    values = load_parameters(parameters)
    with pipeline.connect() as conn:
        run_id = pipeline.process(
            conn, values, lambda stage, seconds: typer.echo(f"  {stage:<14} {seconds:8.1f} s")
        )
    typer.echo(f"Lauf {run_id} geprüft und veröffentlicht. Überblick: parkraum status")


@app.command()
def export(
    target: Annotated[Path, typer.Argument(help="Zielverzeichnis")] = Path("output"),
    file_format: Annotated[str, typer.Option("--format", help="gpkg oder geojson")] = "gpkg",
) -> None:
    """Ergebnis als Dateien schreiben."""
    with pipeline.connect() as conn:
        for path in tools.export(conn, target, file_format):
            typer.echo(f"  {path}")


@app.command()
def status() -> None:
    """Letzte Läufe und Kennzahlen des veröffentlichten Ergebnisses zeigen."""
    with pipeline.connect() as conn:
        if conn.execute("select to_regclass('meta.run')").fetchone() == (None,):
            typer.echo("Noch kein Lauf. Zuerst `parkraum import` und `parkraum process` ausführen.")
            return
        runs = conn.execute(
            "select id, to_char(started_at, 'YYYY-MM-DD HH24:MI'), status,"
            " coalesce(split_part(message, E'\\n', 1), '')"
            " from meta.run order by id desc limit 5"
        ).fetchall()
        for run in runs:
            typer.echo("Lauf {}  {}  {}  {}".format(*run).rstrip())
        if conn.execute("select to_regclass('api.segment')").fetchone() == (None,):
            return
        totals = conn.execute(
            "select count(*), coalesce(sum(length_m), 0) / 1000, coalesce(sum(capacity), 0)"
            " from api.segment"
        ).fetchone()
        coverage = conn.execute(
            "select coalesce(100.0 * sum(length) filter (where status != 'unknown')"
            " / nullif(sum(length), 0), 0)"
            " from (select status, st_length(geom) as length from core.kerb_line) as k"
        ).fetchone()
    typer.echo(
        "{} Segmente, {:.1f} km, {} Stellplätze".format(*(totals or ()))
        + " · {:.1f} % der Straßenseiten erfasst".format(*(coverage or ()))
    )


def main() -> None:
    """Einstiegspunkt: erwartbare Fehler erscheinen ohne Stacktrace."""
    try:
        app()
    except ParkraumError as error:
        typer.secho(f"Fehler: {error}", fg=typer.colors.RED, err=True)
        sys.exit(1)
