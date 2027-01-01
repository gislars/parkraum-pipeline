"""Kommandozeile der Parkraum-Pipeline."""

import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import psycopg
import typer

from parkraum import health as monitoring
from parkraum import history as past
from parkraum import pipeline, regions, tools
from parkraum.config import DEFAULT_PARAMETERS, Parameters, load_parameters
from parkraum.database import Connection, connect, is_set_up, setup
from parkraum.errors import ParkraumError

app = typer.Typer(
    help="Berechnet Parkstreifen und Stellplätze aus OpenStreetMap-Daten.",
    no_args_is_help=True,
    add_completion=False,
)
region_app = typer.Typer(help="Regionen verwalten.", no_args_is_help=True)
app.add_typer(region_app, name="region")

ParametersOption = Annotated[
    Path, typer.Option("--parameters", help="Eigene Parameterdatei statt der mitgelieferten.")
]
JobsOption = Annotated[int, typer.Option(min=1, help="So viele Kachelstapel gleichzeitig rechnen.")]
# Tägliche Änderungen, auf Deutschland beschränkt (ADR 0024).
GERMANY = "https://download.geofabrik.de/europe/germany/updates"
ServerOption = Annotated[
    str, typer.Option(envvar="REPLICATION_SERVER", help="Quelle der OSM-Änderungen.")
]
NameArgument = Annotated[str, typer.Argument(help="Name der Region, z. B. luebeck")]

DOWNLOADS = Path("output/downloads")
DownloadsArgument = Annotated[Path, typer.Argument(help="Zielverzeichnis des Webservers")]
DownloadsJobsOption = Annotated[
    int, typer.Option("--jobs", min=1, help="So viele Regionen gleichzeitig schreiben.")
]
UrlOption = Annotated[
    str, typer.Option(envvar="PUBLIC_URL", help="Adresse, unter der der Webserver erreichbar ist.")
]

PROGRESS_SECONDS = 10
NO_RUN = "Noch kein Lauf. Reihenfolge: import, region add, process"
RETRY_SECONDS = 3600  # nach einem Fehler, sonst fehlten beim täglichen Takt die Daten eines Tages


@app.command("import")
def import_command(
    source: Annotated[Path, typer.Argument(help="OSM-Datei, z. B. data/berlin.osm.pbf")],
) -> None:
    """OSM-Bestand aus einer Datei laden (ersetzt den vorhandenen)."""
    with connect() as conn:
        tools.import_osm(conn, source)
        _record_extent(conn)
        has_regions = bool(regions.listing(conn))
    typer.echo(
        "Import fertig. Weiter mit: parkraum " + ("process" if has_regions else "region add")
    )


@app.command()
def process(
    parameters: ParametersOption = DEFAULT_PARAMETERS,
    jobs: JobsOption = 1,
    everything: Annotated[bool, typer.Option("--all", help="Alles neu berechnen.")] = False,
    retry: Annotated[bool, typer.Option(help="Auch gescheiterte Kacheln erneut.")] = False,
) -> None:
    """Berechnen, was neu ist oder sich geändert hat, und veröffentlichen."""
    values = load_parameters(parameters)
    with connect() as conn:
        result = _process(conn, values, jobs, everything=everything, retry=retry)
    if result.failures:
        raise ParkraumError(
            f"{len(result.failures)} Kacheln sind gescheitert, dort bleibt das alte Ergebnis:\n  "
            + "\n  ".join(list(result.failures.values())[:5])
        )


@app.command()
def update(server: ServerOption = GERMANY) -> None:
    """Neue OSM-Änderungen holen und einspielen, noch ohne Berechnung."""
    with connect() as conn:
        tools.update(conn, server)
        _record_extent(conn)
    typer.echo("OSM-Bestand ist aktuell. Weiter mit: parkraum process")


@app.command()
def follow(  # noqa: PLR0913, PLR0917 - Schalter der Kommandozeile
    server: ServerOption = GERMANY,
    parameters: ParametersOption = DEFAULT_PARAMETERS,
    jobs: JobsOption = 1,
    interval: Annotated[int, typer.Option(min=1, help="Sekunden zwischen zwei Läufen.")] = 86400,
    downloads_every: Annotated[
        float, typer.Option(min=0, help="Stunden zwischen zwei Downloads-Läufen, 0 = nie.")
    ] = 0,
    url: UrlOption = "http://localhost:8080",
) -> None:
    """Dauerhaft aktuell bleiben: Änderungen holen und berechnen, bis zum Abbruch."""
    values = load_parameters(parameters)
    downloads_at = 0.0
    while True:
        started, started_at, error = time.monotonic(), datetime.now(UTC), None
        steps: dict[str, float] = {}
        cells = 0
        typer.echo(f"{datetime.now():%Y-%m-%d %H:%M:%S} Aktualisierung")
        try:
            with connect() as conn:
                try:
                    with _timed(steps, "update"):
                        tools.update(conn, server)
                    with _timed(steps, "extent"):
                        _record_extent(conn)
                finally:
                    # Neue Regionen auch dann rechnen, wenn der Server nicht erreichbar ist.
                    with _timed(steps, "process"):
                        result = _process(conn, values, jobs)
                    cells = result.cells
                    for failure in result.failures.values():
                        typer.echo(f"  Fehler: {failure}", err=True)
                if downloads_every and started >= downloads_at:
                    _write_downloads(conn, values, DOWNLOADS, url, jobs, steps)
                    # Ab Beginn gezählt, sonst fiele bei gleichem Takt jeder zweite Lauf aus.
                    downloads_at = started + downloads_every * 3600
        except ParkraumError as failure:
            error = str(failure)
            typer.echo(f"  Fehler, nächster Versuch folgt: {error}", err=True)
        monitoring.record_round(started_at, error, steps, cells)
        pause = min(interval, RETRY_SECONDS) if error else interval
        time.sleep(max(0, pause - (time.monotonic() - started)))


@app.command()
def health() -> None:
    """Einmal prüfen, ob Daten, Webserver und Festplatte in Ordnung sind."""
    findings = monitoring.check(monitoring.Settings.from_environment())
    for finding in findings:
        typer.echo(str(finding))
    if any(finding.level is monitoring.Level.PROBLEM for finding in findings):
        raise typer.Exit(1)


@app.command()
def monitor() -> None:
    """Dauerhaft prüfen und das Ergebnis an HEALTHCHECK_URL melden, bis zum Abbruch."""
    monitoring.watch(monitoring.Settings.from_environment())


@app.command()
def export(
    target: Annotated[Path, typer.Argument(help="Zielverzeichnis")] = Path("output"),
    file_format: Annotated[str, typer.Option("--format", help="gpkg oder geojson")] = "gpkg",
    region: Annotated[str | None, typer.Option(help="Nur diese Region ausgeben.")] = None,
    parameters: ParametersOption = DEFAULT_PARAMETERS,
) -> None:
    """Ergebnis und Statistik als Dateien schreiben."""
    values = load_parameters(parameters)
    with connect() as conn:
        pipeline.refresh_statistics(conn, values)
        if region is not None and file_format == "gpkg":
            pipeline.refresh_network(conn, values)
        for path in tools.export(conn, target, file_format, region):
            typer.echo(f"  {path}")


@app.command()
def downloads(
    target: DownloadsArgument = DOWNLOADS,
    url: UrlOption = "http://localhost:8080",
    parameters: ParametersOption = DEFAULT_PARAMETERS,
    jobs: DownloadsJobsOption = 1,
) -> None:
    """Alle Regionen zum Herunterladen schreiben, auch in der Form des alten Servers."""
    values = load_parameters(parameters)
    with connect() as conn:
        _write_downloads(conn, values, target, url, jobs)


@app.command()
def network(parameters: ParametersOption = DEFAULT_PARAMETERS) -> None:
    """Straßennetz mit Parkdaten je Region neu berechnen."""
    values = load_parameters(parameters)
    with connect() as conn:
        pipeline.refresh_network(conn, values)
        rows = conn.execute(
            "select region, count(*), sum(capacity) from core.street_section"
            " group by region order by region"
        ).fetchall()
    for region, sections, capacity in rows:
        typer.echo(f"{region}: {sections} Straßenabschnitte, {capacity} Stellplätze")


@app.command()
def statistics(parameters: ParametersOption = DEFAULT_PARAMETERS) -> None:
    """Kennzahlen je Region und Verwaltungsgebiet neu berechnen und zeigen."""
    values = load_parameters(parameters)
    with connect() as conn:
        pipeline.refresh_statistics(conn, values)
        rows = conn.execute(
            "select name, coalesce('Ebene ' || admin_level, 'Region'), capacity,"
            " coalesce(replace(coverage_percent::text, '.', ','), '–'), open_cells"
            " from api.statistics order by length(admin_level) nulls first, admin_level, name"
        ).fetchall()
    for name, level, capacity, coverage, waiting in rows:
        note = f", noch nicht aktuell ({waiting} Kacheln offen)" if waiting else ""
        typer.echo(f"{name} ({level}): {capacity} Stellplätze, {coverage} % erfasst{note}")


@app.command()
def history(
    source: Annotated[Path, typer.Argument(help="OSM-Historie, z. B. data/berlin.osh.pbf")],
    region: Annotated[
        list[str] | None, typer.Option(help="Nur diese Region, mehrfach möglich.")
    ] = None,
    parameters: ParametersOption = DEFAULT_PARAMETERS,
) -> None:
    """Den früheren Verlauf der Erfassung einmalig aus einer OSM-Historie lesen."""
    values = load_parameters(parameters)
    with connect() as conn:
        pipeline.refresh_statistics(conn, values)
        # Nacheinander: osmium braucht je Region viele GB Arbeitsspeicher.
        for name in region or [entry[0] for entry in regions.listing(conn)]:
            started = time.monotonic()
            days = past.read(conn, source, name, values.history)
            typer.echo(f"  {name}: {days} Monate, {time.monotonic() - started:.0f} s")
        past.record(conn, values.history)
    typer.echo("Verlauf gelesen. Auf der Website erscheint er mit: parkraum downloads")


@app.command("history-save")
def history_save(
    target: Annotated[Path, typer.Argument(help="Zieldatei, z. B. output/history.csv")],
) -> None:
    """Den Verlauf als CSV sichern, auch zum Übertragen auf einen anderen Server."""
    with connect() as conn:
        typer.echo(f"{past.save(conn, target)} Werte in {target}")


@app.command("history-load")
def history_load(
    source: Annotated[Path, typer.Argument(help="Datei von history-save")],
) -> None:
    """Einen gesicherten Verlauf ergänzen; vorhandene Tage werden ersetzt."""
    with connect() as conn:
        count = past.load(conn, source)
    typer.echo(f"{count} Werte gelesen. Auf der Website erscheinen sie mit: parkraum downloads")


@app.command()
def prepare() -> None:
    """Tabellen und Leserollen für Webserver und Prüfdienst anlegen, ohne zu rechnen."""
    with connect() as conn:
        setup(conn)


@app.command()
def status() -> None:
    """Letzte Läufe, Regionen und Kennzahlen des Ergebnisses zeigen."""
    with connect() as conn:
        if not is_set_up(conn):
            typer.echo(NO_RUN)
            return
        found = regions.listing(conn)
        runs = conn.execute(
            "select id, to_char(started_at, 'YYYY-MM-DD HH24:MI'), status, cells,"
            " coalesce(split_part(message, E'\\n', 1), '')"
            " from meta.run order by id desc limit 5"
        ).fetchall()
        totals = conn.execute(
            "select count(*), coalesce(sum(length_m), 0) / 1000, coalesce(sum(capacity), 0)"
            " from api.segment"
        ).fetchone()
        lots = conn.execute(
            "select count(*), coalesce(sum(capacity), 0) from api.parking_lot"
        ).fetchone()
        coverage = conn.execute(
            "select coalesce(100.0 * sum(length_m) filter (where status != 'unknown')"
            " / nullif(sum(length_m), 0), 0) from api.kerb_line where status != 'not_expected'"
        ).fetchone()
    if not runs:
        typer.echo(NO_RUN)
        return
    for run in runs:
        typer.echo("Lauf {}  {}  {}  {} Kacheln  {}".format(*run).rstrip())
    _echo_regions(found)
    typer.echo(
        "{} Segmente, {:.1f} km, {} Stellplätze".format(*(totals or ()))
        + " · {:.1f} % der Straßenseiten erfasst".format(*(coverage or ()))
    )
    typer.echo("{} Parkplätze und Garagen abseits der Straße, {} Stellplätze".format(*(lots or ())))


@region_app.command("add")
def region_add(
    name: NameArgument,
    relation: Annotated[int | None, typer.Option(help="OSM-Relation einer Grenze.")] = None,
    geojson: Annotated[Path | None, typer.Option(help="Datei mit der Fläche.")] = None,
    bbox: Annotated[str | None, typer.Option(help="West,Süd,Ost,Nord in Grad.")] = None,
) -> None:
    """Region hinzufügen; der nächste Lauf berechnet sie."""
    if sum(value is not None for value in (relation, geojson, bbox)) != 1:
        raise ParkraumError("Bitte genau eine Grenze angeben: --relation, --geojson oder --bbox")
    with connect() as conn:
        if relation is not None:
            cells = regions.add_relation(conn, name, relation)
        elif geojson is not None:
            cells = regions.add_geojson(conn, name, geojson)
        else:
            cells = regions.add_bbox(conn, name, bbox or "")
    typer.echo(f"Region {name} angelegt, {cells} neue Kacheln warten auf den nächsten Lauf.")


@region_app.command("remove")
def region_remove(name: NameArgument) -> None:
    """Region und ihre Ergebnisse entfernen, soweit keine andere sie braucht."""
    with connect() as conn:
        regions.remove(conn, name)
    typer.echo(f"Region {name} entfernt.")


@region_app.command("list")
def region_list() -> None:
    """Regionen und ihren Stand zeigen."""
    with connect() as conn:
        found = regions.listing(conn)
    _echo_regions(found)
    if not found:
        typer.echo("Noch keine Region. Anlegen mit: parkraum region add")


@region_app.command("search")
def region_search(text: Annotated[str, typer.Argument(help="Teil des Namens")]) -> None:
    """Relation einer Verwaltungsgrenze im Bestand suchen."""
    with connect() as conn:
        found = regions.search(conn, text)
    for relation_id, name, level in found:
        typer.echo(f"  {relation_id:>10}  {name} (Ebene {level})")
    if not found:
        typer.echo("Nichts gefunden.")


@contextmanager
def _timed(steps: dict[str, float], step: str) -> Iterator[None]:
    """Merkt sich die Dauer eines Schritts, auch wenn er scheitert."""
    started = time.monotonic()
    try:
        yield
    finally:
        steps[step] = time.monotonic() - started


def _record_extent(conn: Connection) -> None:
    try:
        pipeline.record_extent(conn)
    except psycopg.Error as error:
        # Nur ein Messwert: Der Bestand selbst ist aktuell.
        typer.echo(f"  Lage der OSM-Daten nicht gemessen: {error}", err=True)


def _write_downloads(  # noqa: PLR0913, PLR0917 - reicht die Schalter der Kommandozeile durch
    conn: Connection,
    parameters: Parameters,
    target: Path,
    url: str,
    jobs: int,
    steps: dict[str, float] | None = None,
) -> None:
    steps = {} if steps is None else steps
    with _timed(steps, "statistics"):
        pipeline.refresh_statistics(conn, parameters)
    with _timed(steps, "network"):
        pipeline.refresh_network(conn, parameters)
    with _timed(steps, "downloads"):
        past.record(conn, parameters.history)
        written = tools.write_downloads(conn, target, url, jobs)
        written += past.write(conn, target, parameters.history)
    typer.echo(f"  {len(written)} Dateien in {target}")


def _echo_regions(found: list[tuple[str, str, int, int, int]]) -> None:
    for name, source, done, waiting, failed in found:
        state = f"{waiting} Kacheln warten" if waiting else "aktuell"
        if failed:
            state += f", {failed} gescheitert"
        typer.echo(f"Region {name} ({source}): {done} Kacheln fertig, {state}")


def _process(
    conn: Connection,
    parameters: Parameters,
    jobs: int,
    *,
    everything: bool = False,
    retry: bool = False,
) -> pipeline.Result:
    started = last = time.monotonic()

    def report(result: pipeline.Result) -> None:
        nonlocal last
        if time.monotonic() - last >= PROGRESS_SECONDS:
            last = time.monotonic()
            typer.echo(f"  {result.cells} Kacheln fertig, {last - started:.0f} s")

    result = pipeline.process(
        conn, parameters, jobs=jobs, everything=everything, retry=retry, report=report
    )
    try:
        pipeline.record_issues(conn)
    except psycopg.Error as error:
        # Das Ergebnis ist veröffentlicht, der nächste Lauf holt den Vergleich nach.
        typer.echo(f"  Verlauf der Hinweise nicht gespeichert: {error}", err=True)
    if result.run_id is None:
        typer.echo("  Nichts zu tun, alles ist aktuell.")
        return result
    for stage, seconds in sorted(result.stages.items()):
        typer.echo(f"  {stage:<14} {seconds:8.1f} s")
    typer.echo(
        f"Lauf {result.run_id}: {result.cells} Kacheln in {time.monotonic() - started:.1f} s"
        " veröffentlicht. Überblick: parkraum status"
    )
    return result


def main() -> None:
    """Einstiegspunkt: erwartbare Fehler erscheinen ohne Stacktrace."""
    try:
        app()
    except ParkraumError as error:
        typer.secho(f"Fehler: {error}", fg=typer.colors.RED, err=True)
        sys.exit(1)
