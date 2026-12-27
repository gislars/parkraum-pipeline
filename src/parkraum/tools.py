"""Aufrufe der externen Programme osm2pgsql, osm2pgsql-replication und ogr2ogr."""

import csv
import json
import os
import re
import sqlite3
import subprocess
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from parkraum.database import (
    LOCK_RAW_DATA,
    LOCK_RESULT,
    Connection,
    connect,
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
# Je Ebene ein Stil für QGIS. Statt Farben stehen dort Namen aus `colors.mjs`.
QGIS_STYLES = Path(__file__).parent / "qgis"
# Im Image liegt eine Kopie neben dieser Datei, siehe Dockerfile.
COLORS = (
    Path(__file__).parent / "colors.mjs",
    Path(__file__).parents[2] / "web" / "site" / "colors.mjs",
)
EXPORT_LAYERS = (
    "segment",
    "space",
    "kerb_line",
    "parking_area",
    "parking_lot",
    "parking_entrance",
    "statistics",
)
EXPORT_DRIVERS = {"gpkg": "GPKG", "geojson": "GeoJSON"}
# Die Statistik gibt es immer auch ohne Geometrie für die Tabellenkalkulation.
TABLE_DRIVERS = {"csv": "CSV", "xlsx": "XLSX"}

# Quellenangabe in allen Exporten
ATTRIBUTION = "© OpenStreetMap-Mitwirkende, https://www.openstreetmap.org/copyright"
DATA_LICENSE = "Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/"
SOURCE_NOTE = "QUELLE.txt"
README = "README.txt"
FILE_LIST = "files.json"

# Steht in den Tabellen vor den Spalten, deren Beschreibung aus `core.sql` kommt.
TABLE_HINTS = (
    "Gebiete überlappen sich, zum Beispiel Stadt, Bezirk und Ortsteil:"
    " nur innerhalb einer Ebene summieren (admin_level).",
    "Zahlen nie ohne coverage_percent weitergeben: Wo wenig erfasst ist, sind auch sie zu klein.",
    "Stellplätze sind meist geschätzt, siehe capacity_estimated und lot_capacity_estimated.",
)

# Dateien der alten Schnittstelle (ADR 0021)
OLD_TABLES = ("parking_lanes", "parking_spaces", "parking_segments")
OLD_FILES = {
    "parking_segments_{}.gpkg": "Parkstreifen und Straßenseiten ohne Parken",
    "parking_spaces_{}.gpkg": "Ein Punkt je Stellplatz am Straßenrand",
    "parking_lanes_{}.gpkg": "Alle Straßenseiten",
    "region_{}.geojson": "Kennzahlen je Verwaltungsgebiet",
    "summary_{}.geojson": "Dieselbe Datei unter zweitem Namen",
}
LICENSE = (
    "These data sets are made available under the Open Database License:"
    " http://opendatacommons.org/licenses/odbl/1.0/. Any rights in individual contents of the"
    " database are licensed under the Database Contents License:"
    " http://opendatacommons.org/licenses/dbcl/1.0/"
)
_REGION_LABELS = """
    select r.name, coalesce(b.name, initcap(translate(r.name, '_', '-')))
    from meta.region as r
    left join osm.boundary as b on r.source = 'relation ' || b.relation_id
    order by r.name
"""
_REGION_SUMMARY = """
    with place as (
        select b.*, st_pointonsurface(b.geom) as geom_label
        from processing.boundaries_stats as b
        inner join core.statistics as s on b.id = s.relation_id
        where %(region)s = any(s.regions)
    ),
    feature as (
        select
            p.id, p.name, p.admin_level, p.area_sqkm, p.street_side_km, p.lane_km,
            p.d_other_km, p.sum_km, p.length_wo_dual_carriageway,
            round(p.done_percent) as done_percent, p.geom,
            st_asgeojson(p.geom_label)::json as geom_label,
            (
                select json_agg(st_asgeojson(c.*)::json order by c.admin_level, c.name)
                from (
                    select b.* from processing.boundaries_stats as b
                    inner join place as q on b.id = q.id
                    where q.admin_level > p.admin_level and st_contains(p.geom, q.geom_label)
                ) as c
            ) as childs
        from place as p
    ),
    -- Städte ohne passende Ebene: wenigstens die Grenze, die Projektseite liest daraus die Lage.
    outline as (
        select st_transform(geom, 4326) as geom from meta.region where name = %(region)s
    )
    select json_build_object(
        'type', 'FeatureCollection',
        'license', 'ODbL 1.0, https://opendatacommons.org/licenses/odbl/',
        'attribution', 'OpenStreetMap, https://www.openstreetmap.org/copyright',
        'bbox', (select st_extent(geom)::text from outline),
        'center', (
            select st_asgeojson(st_centroid(st_extent(geom)::geometry))::json from outline
        ),
        'timestamp_export', to_char(
            statement_timestamp() at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS"+00:00"'
        ),
        'timestamp_osm', (
            select value from osm.osm2pgsql_properties where property = 'current_timestamp'
        ),
        'features', coalesce(
            (
                select json_agg(st_asgeojson(f.*, 'geom')::json order by f.admin_level, f.name)
                from feature as f
            ),
            (select json_agg(st_asgeojson(o.*)::json) from outline as o)
        )
    )
"""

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
    statistics_condition = suffix = ""
    if region is not None:
        if conn.execute("select 1 from meta.region where name = %s", (region,)).fetchone() is None:
            raise ParkraumError(f"Die Region {region} gibt es nicht.")
        statistics_condition = f" where '{region}' = any(t.regions)"
        target = target / region
        # Sonst hießen die Dateien aller Regionen nach dem Herunterladen gleich.
        suffix = f"_{region}"
    target.mkdir(parents=True, exist_ok=True)
    source = _source(conn)
    columns = _statistics_columns(conn)
    written = [_write_note(target, source, columns)]
    for layer in EXPORT_LAYERS:
        if layer == "statistics":
            where = statistics_condition
        else:
            where = _inside(f"api.{layer}", region) if region else ""
        query = f"select t.* from api.{layer} as t{where}"  # noqa: S608
        written.append(
            _write(target / f"{layer}{suffix}.{file_format}", query, source, style=layer)
        )
    names = ", ".join(f"t.{name}" for name in columns)
    query = (
        f"select {names} from api.statistics as t{statistics_condition}"  # noqa: S608
        " order by length(t.admin_level) nulls first, t.admin_level, t.name"
    )
    for extension in TABLE_DRIVERS:
        path = target / f"statistics{suffix}.{extension}"
        written.append(_write(path, query, source, columns))
    return written


def write_downloads(conn: Connection, target: Path, url: str, jobs: int = 1) -> list[Path]:
    """Schreibt alle Regionen zum Herunterladen, dazu die Dateien der alten Schnittstelle."""
    regions = conn.execute(_REGION_LABELS).fetchall()
    with ThreadPoolExecutor(jobs) as executor:
        files = executor.map(lambda region: _write_region(target, region[0]), regions)
        written = [path for paths in files for path in paths]
    for region, label in regions:
        written += _describe_files(conn, target / region, region, label)
    today = f"{datetime.now(UTC):%d.%m.%Y}"
    kinds = [(table, "gpkg") for table in OLD_TABLES] + [("summary", "geojson")]
    entries = [
        {
            "name": region,
            "label": label,
            "lastUpdate": today,
            "point": "",
            "borderURL": "",
            "exports": [
                {"name": name, "file_type": kind, "lastUpdate": today} for name, kind in kinds
            ],
        }
        for region, label in regions
    ]
    index = {
        "regions": {"region": entries},
        "export_url_prefix": f"{url.rstrip('/')}/export/",
        "license": LICENSE,
    }
    written.append(
        write_text(target / "exports.json", json.dumps(index, ensure_ascii=False, indent=2))
    )
    return written


def _write_region(target: Path, region: str) -> list[Path]:
    """Alle Dateien einer Region, mit eigener Verbindung für gleichzeitige Läufe."""
    folder = target / region
    with connect() as conn:
        written = export(conn, target, "gpkg", region)
        row = conn.execute(_REGION_SUMMARY, {"region": region}).fetchone()
        source = _source(conn)
    for table in OLD_TABLES:
        where = _inside(f"processing.{table}", region)
        query = f"select t.* from processing.{table} as t{where}"  # noqa: S608
        written.append(_write(folder / f"{table}_{region}.gpkg", query, source))
    summary = json.dumps(row[0] if row else None, ensure_ascii=False)
    # Zwei Namen für dieselbe Datei, wie auf dem alten Server.
    for name in (f"summary_{region}", f"region_{region}"):
        written.append(write_text(folder / f"{name}.geojson", summary))
    return written


def _describe_files(conn: Connection, folder: Path, region: str, label: str) -> list[Path]:
    """Beschreibt die Dateien einer Region, als README und als Liste für die Website."""
    # Die Beschreibung der Tabellen kommt wie in der API aus `core.sql`.
    layers: dict[str, str] = dict(
        conn.execute(
            "select relname, obj_description(oid, 'pg_class') from pg_class"
            " where relnamespace = 'api'::regnamespace"
        ).fetchall()
    )
    sections = {
        "Daten": {
            **{f"{layer}_{region}.gpkg": layers[layer] for layer in EXPORT_LAYERS},
            f"statistics_{region}.xlsx": "Dieselben Kennzahlen für Excel, mit Erläuterung",
            f"statistics_{region}.csv": "Dieselben Kennzahlen als einfache Tabelle",
        },
        "Für ältere Anwendungen, gleiche Daten in alter Form": {
            name.format(region): text for name, text in OLD_FILES.items()
        },
        "Begleitdateien": {
            SOURCE_NOTE: "Quelle, Lizenz, Datenstand und Spalten der Statistik",
            "history.json": "Verlauf der Erfassung für das Diagramm auf der Website",
            FILE_LIST: "Diese Übersicht für die Website",
        },
    }
    internal = {"history.json", FILE_LIST}
    described = [
        {
            "title": title,
            "files": [
                {"name": name, "text": text, "bytes": (folder / name).stat().st_size}
                for name, text in files.items()
                if name not in internal
            ],
        }
        for title, files in sections.items()
    ]
    osm_timestamp = _source(conn).get("Datenstand")
    written = max((folder / name).stat().st_mtime for name in sections["Daten"])
    created_at = f"{datetime.fromtimestamp(written, UTC):%Y-%m-%dT%H:%M:%SZ}"
    listing = {
        "osm_timestamp": osm_timestamp,
        "created_at": created_at,
        "sections": described,
    }
    width = max(len(name) for files in sections.values() for name in files)
    lines = [
        f"Parkraum-Daten: {label}",
        f"OSM-Datenstand: {osm_timestamp or 'nicht bekannt'}",
        f"Erstellt: {created_at}",
        "",
    ]
    for title, files in sections.items():
        lines += [title, *(f"  {name:{width}}  {text}" for name, text in files.items()), ""]
    lines += [
        "GeoPackage (.gpkg) und GeoJSON öffnet zum Beispiel QGIS. Koordinaten: WGS 84 (EPSG:4326).",
        "Die Kartendateien unter „Daten“ öffnet QGIS gleich in den Farben der Website.",
        "Bei Nutzung oder Weitergabe Quelle und Lizenz nennen: © OpenStreetMap-Mitwirkende, ODbL",
    ]
    return [
        write_text(folder / README, "\n".join(lines) + "\n"),
        write_text(folder / FILE_LIST, json.dumps(listing, ensure_ascii=False, indent=2)),
    ]


def _inside(view: str, region: str) -> str:
    """Bedingung für Objekte `t` der View in der Region, gesucht vom Gebiet aus über den Index."""
    # Der Name ist geprüft: Regionen bestehen nur aus a-z, 0-9, - und _.
    return (
        " where t.id in (with part as materialized (select st_transform(geom, 4326) as geom"  # noqa: S608
        f" from meta.region_part where region = '{region}')"
        # `offset 0` hält die Suche je Teilfläche zusammen. Nur so nutzt PostgreSQL den Index auch
        # bei Views aus mehreren Tabellen, sonst liest es sie für jede Teilfläche ganz.
        " select o.id from part as p cross join lateral ("
        f"select v.id from {view} as v where st_intersects(p.geom, v.geom) offset 0) as o)"
    )


def _source(conn: Connection) -> dict[str, str]:
    """Herkunft, Lizenz und Stand der Daten."""
    row = conn.execute(
        "select value from osm.osm2pgsql_properties where property = 'current_timestamp'"
    ).fetchone()
    source = {"Quelle": ATTRIBUTION, "Lizenz": DATA_LICENSE}
    if row and row[0]:
        source["Datenstand"] = row[0]
    return source


def _statistics_columns(conn: Connection) -> dict[str, str]:
    """Spalten der Statistik ohne Geometrie, mit ihrer Beschreibung."""
    return dict(
        conn.execute(
            "select attname, coalesce(col_description(attrelid, attnum), '') from pg_attribute"
            " where attrelid = 'api.statistics'::regclass and attnum > 0 and not attisdropped"
            " and attname != 'geom' order by attnum"
        ).fetchall()
    )


def _write_note(target: Path, source: dict[str, str], columns: dict[str, str]) -> Path:
    """Angaben zum Mitgeben, vor allem für CSV: Dort hätten sie keinen Platz."""
    lines = [f"{name}: {value}" for name, value in source.items()]
    text = (
        "Parkraum-Daten, berechnet aus OpenStreetMap\n\n" + "\n".join(lines) + "\n\n"
        "Wer die Daten nutzt oder weitergibt, muss Quelle und Lizenz nennen, zum Beispiel so:\n"
        "Daten: © OpenStreetMap-Mitwirkende, ODbL\n"
        "Wer eine veränderte Datenbank veröffentlicht, muss sie unter derselben Lizenz anbieten.\n"
        "\nZur Statistik als CSV und Excel:\n"
        + "".join(f"- {hint}\n" for hint in TABLE_HINTS)
        + "\n"
        + "".join(f"{name}: {meaning}\n" for name, meaning in columns.items())
    )
    return write_text(target / SOURCE_NOTE, text)


def _source_options(driver: str, source: dict[str, str]) -> list[str]:
    """Quellenangabe in der Form, die das Dateiformat vorsieht."""
    text = ". ".join(f"{name}: {value}" for name, value in source.items())
    if driver == "GPKG":
        entries = [f"{name.upper()}={value}" for name, value in source.items()]
        return [
            "-lco",
            f"DESCRIPTION={text}",
            *(part for entry in entries for part in ("-mo", entry)),
        ]
    if driver == "GeoJSON":
        members = {"attribution": source["Quelle"], "license": source["Lizenz"]}
        if "Datenstand" in source:
            members["timestamp_osm"] = source["Datenstand"]
        return ["-lco", f"FOREIGN_MEMBERS_COLLECTION={json.dumps(members, ensure_ascii=False)}"]
    return []


def _add_sheets(path: Path, source: dict[str, str], columns: dict[str, str]) -> None:
    """Weitere Tabellenblätter: was die Spalten bedeuten und woher die Daten kommen."""
    hints = [("Hinweis", hint) for hint in TABLE_HINTS]
    sheets = {
        "Erläuterung": [("Spalte", "Bedeutung"), *hints, *columns.items()],
        "Quelle": [("Angabe", "Wert"), *source.items()],
    }
    with TemporaryDirectory() as folder:
        table = Path(folder) / "sheet.csv"
        for name, rows in sheets.items():
            with table.open("w", encoding="utf-8", newline="") as file:
                csv.writer(file).writerows(rows)
            _run(["ogr2ogr", "-f", "XLSX", "-update", str(path), str(table), "-nln", name])


def map_colors() -> dict[str, str]:
    """Farben der Karte, gemeinsam mit der Website."""
    text = next(path for path in COLORS if path.exists()).read_text(encoding="utf-8")
    return dict(json.loads(text.rpartition("export default")[2]))


def qgis_style(layer: str) -> str | None:
    """Stil einer Ebene, setzt Farben ein: `{green}`, mit Deckkraft `{parking_lot:0.6}`."""
    path = QGIS_STYLES / f"{layer}.qml"
    if not path.exists():
        return None
    colors = map_colors()

    def insert(match: re.Match[str]) -> str:
        red, green, blue = bytes.fromhex(colors[match[1]][1:])
        return f"{red},{green},{blue},{round(255 * float(match[2] or 1))}"

    return re.sub(r"\{(\w+)(?::([\d.]+))?\}", insert, path.read_text(encoding="utf-8"))


def _add_style(path: Path, table: str, qml: str) -> None:
    """Legt den Stil so ab, wie QGIS ihn selbst in einem GeoPackage speichert."""
    with closing(sqlite3.connect(path)) as file, file:
        file.execute(
            "create table layer_styles (id integer primary key autoincrement not null,"
            " f_table_catalog text(256), f_table_schema text(256), f_table_name text(256),"
            " f_geometry_column text(256), styleName text(30), styleQML text, styleSLD text,"
            " useAsDefault boolean, description text, owner text(30), ui text(30),"
            " update_time datetime default (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')))"
        )
        file.execute(
            "insert into gpkg_contents (table_name, data_type, identifier)"
            " values ('layer_styles', 'attributes', 'layer_styles')"
        )
        file.execute(
            "insert into layer_styles (f_table_catalog, f_table_schema, f_table_name,"
            " f_geometry_column, styleName, styleQML, styleSLD, useAsDefault, description, owner)"
            " values ('', '', ?, 'geom', 'Parkraum', ?, '', 1, 'Farben wie auf der Karte', '')",
            (table, qml),
        )


def write_text(path: Path, content: str) -> Path:
    """Schreibt die Datei vollständig und ersetzt sie dann."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.partial")
    partial.write_text(content, encoding="utf-8")
    partial.replace(path)
    return path


def _write(
    path: Path,
    query: str,
    source: dict[str, str],
    columns: dict[str, str] | None = None,
    style: str | None = None,
) -> Path:
    """Schreibt erst vollständig und ersetzt dann: keine halben Dateien."""
    driver = {**EXPORT_DRIVERS, **TABLE_DRIVERS}[path.suffix[1:]]
    partial = path.with_name(f".{path.stem}.partial{path.suffix}")
    partial.unlink(missing_ok=True)
    database = f"PG:dbname={os.environ.get('PGDATABASE', 'postgres')}"
    # Excel erlaubt für Tabellenblätter nur 31 Zeichen, mit langem Namen der Region wären es mehr.
    layer = "statistics" if driver == "XLSX" else path.stem
    options = ["-sql", query, "-nln", layer, *_source_options(driver, source)]
    _run(["ogr2ogr", "-f", driver, str(partial), database, *options])
    if driver == "XLSX":
        _add_sheets(partial, source, columns or {})
    if driver == "GPKG" and style and (qml := qgis_style(style)):
        _add_style(partial, path.stem, qml)
    partial.replace(path)
    return path


def _run(command: list[str]) -> None:
    try:
        # ogr2ogr liest mit einem Cursor. PostgreSQL soll dafür planen, dass alles gelesen wird.
        options = f"{os.environ.get('PGOPTIONS', '')} -c cursor_tuple_fraction=1"
        subprocess.run(command, check=True, env={**os.environ, "PGOPTIONS": options})
    except FileNotFoundError as error:
        raise ParkraumError(
            f"{command[0]} ist nicht installiert. Im Container ist es enthalten, siehe README."
        ) from error
    except subprocess.CalledProcessError as error:
        raise ParkraumError(f"{command[0]} ist fehlgeschlagen, Meldung siehe oben.") from error
