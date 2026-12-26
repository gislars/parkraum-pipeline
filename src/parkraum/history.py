"""Verlauf der Erfassung: aus der OSM-Historie und fortlaufend aus dem Bestand (ADR 0027)."""

import csv
import io
import json
import os
import re
import subprocess
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from operator import attrgetter
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import psycopg
from lupa.lua54 import LuaRuntime

from parkraum.config import HistoryParameters
from parkraum.database import (
    LOCK_RESULT,
    SQL_DIR,
    Connection,
    execute,
    lock,
    require_raw_data,
    setup,
)
from parkraum.errors import ParkraumError
from parkraum.tools import ATTRIBUTION, DATA_LICENSE, write_text

LUA_DIR = Path(__file__).parent / "lua"
# Dieselben Straßen wie in style.lua, ein Test vergleicht beide.
ROAD_TYPES = {
    *("primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link"),
    *("residential", "living_street", "pedestrian", "road", "unclassified", "service"),
}
# Hier ist eine fehlende Angabe keine Datenlücke.
ONLY_IF_RECORDED = {"service", "pedestrian"}
# Namen und Konten der Mapper fallen schon beim Zuschneiden weg.
WITHOUT_USERS = "osh.pbf,add_metadata=version+timestamp"
COLUMNS = ["place_id", "day", "none_km", "old_km", "new_km"]
OPL = "opl,add_metadata=version+timestamp"

Sides = tuple[str | None, str | None]
Values = list[tuple[date, float]]


@dataclass(frozen=True)
class Version:
    """Eine Fassung eines Punkts oder einer Straße."""

    id: int
    visible: bool
    time: str  # ISO 8601 in UTC, lässt sich als Text vergleichen
    tags: dict[str, str]
    refs: tuple[int, ...]
    position: tuple[str, str] | None


@dataclass(frozen=True)
class State:
    """Eine Straße zwischen zwei Tagen, unverändert erfasst."""

    way_id: int
    from_day: date
    to_day: date | None
    until: str  # Ende der Fassung, bis dahin gelten auch verschobene Punkte
    sides: Sides
    refs: tuple[int, ...]


class Rules:
    """Wertet die Tags einer Fassung mit denselben Lua-Regeln aus wie der Import."""

    def __init__(self) -> None:
        """Lädt die Regeln einmal; gleiche Tags werden nur einmal ausgewertet."""
        self._lua = LuaRuntime(unpack_returned_tuples=True)
        self._lua.globals().package.path = f"{LUA_DIR}/?.lua"
        loaded = self._lua.require("parking")
        self._parking = loaded[0] if isinstance(loaded, tuple) else loaded
        self._known: dict[tuple[tuple[str, str], ...], frozenset[str]] = {}

    def sides(self, tags: dict[str, str]) -> Sides | None:
        """Je Seite `new`, `old`, `none` oder None, wenn sie nicht zählt."""
        highway = tags.get("highway")
        if highway not in ROAD_TYPES or tags.get("area") == "yes":
            return None
        recorded = self._recorded(tags)
        empty = None if highway in ONLY_IF_RECORDED else "none"

        def state(side: str) -> str | None:
            if side in recorded:
                return "new"
            is_old = f"parking:lane:{side}" in tags or "parking:lane:both" in tags
            return "old" if is_old else empty

        left, right = state("left"), state("right")
        return (left, right) if left or right else None

    def _recorded(self, tags: dict[str, str]) -> frozenset[str]:
        relevant = {key: value for key, value in tags.items() if key.startswith("parking:")}
        if not relevant:
            return frozenset()
        if "operator:type" in tags:
            relevant["operator:type"] = tags["operator:type"]
        key = tuple(sorted(relevant.items()))
        if key not in self._known:
            found, _ = self._parking.parse(self._lua.table_from(relevant))
            self._known[key] = frozenset(row.side for row in found.values())
        return self._known[key]


def read(conn: Connection, source: Path, region: str, parameters: HistoryParameters) -> int:
    """Liest den Verlauf einer Region aus einer Historiendatei; liefert die Zahl der Tage."""
    row = conn.execute(
        "select st_asgeojson(st_multi(st_transform(st_buffer("
        "st_simplifypreservetopology(geom, 100), 500), 4326)), 6) from meta.region where name = %s",
        (region,),
    ).fetchone()
    if row is None:
        raise ParkraumError(f"Die Region {region} gibt es nicht.")
    # Im Container liegt /tmp im Arbeitsspeicher, output/ auf der Festplatte.
    parent = Path("output") if os.access("output", os.W_OK) else None
    with TemporaryDirectory(prefix=".history-", dir=parent) as folder:
        extract = _extract(source, Path(folder), json.loads(row[0])["coordinates"])
        states, last_edit = _states(extract, parameters.start_year)
        positions = _positions(extract, states)
        with conn.transaction():
            conn.execute("set local search_path to pg_temp, public")
            _load_parameters(conn, parameters)
            conn.execute(
                "create table history_place as"
                " select id as place_id from core.statistics where %s = any(regions)",
                (region,),
            )
            conn.execute("create table history_day (day date)")
            days = _months(parameters.start_year, last_edit)
            with conn.cursor() as cursor:
                cursor.executemany("insert into history_day values (%s)", [(day,) for day in days])
            conn.execute(
                "create table road_state (from_day date, to_day date, left_state text,"
                " right_state text, geom geometry)"
            )
            with (
                conn.cursor() as cursor,
                cursor.copy(
                    "copy road_state (from_day, to_day, left_state, right_state, geom) from stdin"
                ) as copy,
            ):
                for state in states:
                    if line := _line(state, positions):
                        copy.write_row((state.from_day, state.to_day, *state.sides, line))
            conn.execute(
                "delete from meta.history as h using history_place as p"
                " where h.place_id = p.place_id and h.day <= %s",
                (last_edit,),
            )
            execute(conn, SQL_DIR / "history.sql")
            execute(conn, SQL_DIR / "history_thin.sql")
        conn.execute("discard temp")
    return len(days)


def record(conn: Connection, parameters: HistoryParameters) -> None:
    """Hält den heutigen Stand aller Gebiete fest. Braucht eine aktuelle Statistik."""
    busy = "Gerade läuft ein Import. Bitte danach erneut versuchen."
    with lock(conn, LOCK_RESULT, busy, shared=True):
        require_raw_data(conn)
        with conn.transaction():
            conn.execute("set local search_path to pg_temp, public")
            _load_parameters(conn, parameters)
            execute(conn, SQL_DIR / "history_present.sql")
            execute(conn, SQL_DIR / "history.sql")
            execute(conn, SQL_DIR / "history_thin.sql")
        conn.execute("discard temp")


def write(conn: Connection, target: Path, parameters: HistoryParameters) -> list[Path]:
    """Schreibt je Region die Datei, aus der die Website das Diagramm zeichnet."""
    regions = conn.execute("select name from meta.region order by name").fetchall()
    return [
        write_text(
            target / name / "history.json",
            json.dumps(_summary(conn, name, parameters), ensure_ascii=False, separators=(",", ":")),
        )
        for (name,) in regions
    ]


def save(conn: Connection, target: Path) -> int:
    """Schreibt den ganzen Verlauf als CSV, zum Sichern oder für einen anderen Server."""
    rows = []
    # Nur lesen: `setup` würde auf laufende Berechnungen warten.
    if conn.execute("select to_regclass('meta.history')").fetchone() != (None,):
        rows = conn.execute(
            "select place_id, day, none_km, old_km, new_km from meta.history order by place_id, day"
        ).fetchall()
    if not rows:
        raise ParkraumError("Es gibt noch keinen Verlauf. Einlesen mit: parkraum history")
    text = io.StringIO()
    csv.writer(text, lineterminator="\n").writerows([COLUMNS, *rows])
    write_text(target, text.getvalue())
    return len(rows)


def load(conn: Connection, source: Path) -> int:
    """Ergänzt den Verlauf aus einer CSV von `save`; bei gleichem Tag gilt die Datei."""
    try:
        with source.open(encoding="utf-8", newline="") as file:
            header, *rows = csv.reader(file)
    except (OSError, UnicodeDecodeError, ValueError, csv.Error) as error:
        raise ParkraumError(f"{source} ist keine lesbare CSV-Datei: {error}") from error
    if header != COLUMNS:
        raise ParkraumError(f"{source} braucht die Spalten {', '.join(COLUMNS)}.")
    setup(conn)
    try:
        with conn.transaction():
            conn.execute("set local search_path to pg_temp, public")
            conn.execute("create table loaded (like meta.history including all)")
            with conn.cursor() as cursor, cursor.copy("copy loaded from stdin") as copy:
                for row in rows:
                    copy.write_row(row)
            conn.execute(
                "insert into meta.history (place_id, day, none_km, old_km, new_km)"
                " select place_id, day, none_km, old_km, new_km from loaded"
                " on conflict (place_id, day) do update set none_km = excluded.none_km,"
                " old_km = excluded.old_km, new_km = excluded.new_km"
            )
            conn.execute("create table history_place as select distinct place_id from loaded")
            execute(conn, SQL_DIR / "history_thin.sql")
    except (psycopg.DataError, psycopg.IntegrityError) as error:
        raise ParkraumError(f"{source} enthält ungültige Werte: {error}") from error
    conn.execute("discard temp")
    return len(rows)


def begin(values: Values, parameters: HistoryParameters) -> date | None:
    """Ab wann das Diagramm beginnt: kurz vor dem ersten Anstieg, None ohne Anstieg."""
    rise = next(
        (day for day, value in values if value > values[0][1] + parameters.rise_points), None
    )
    if rise is None:
        return None
    year = (rise.year * 12 + rise.month - 1 - parameters.lead_months) // 12
    year = min(year, values[-1][0].year - parameters.min_years + 1)
    return max(date(year, 1, 1), values[0][0])


def parse(line: str) -> Version:
    """Liest eine Zeile im Textformat OPL von osmium."""
    fields = {part[0]: part[1:] for part in line.split(" ")[1:] if part}
    tags = {}
    for tag in filter(None, fields.get("T", "").split(",")):
        key, value = tag.split("=", 1)
        tags[_unescape(key)] = _unescape(value)
    refs = tuple(int(ref[1:].split("x")[0]) for ref in fields.get("N", "").split(",") if ref)
    position = (fields["x"], fields["y"]) if fields.get("x") and fields.get("y") else None
    return Version(
        int(line[1 : line.index(" ")]), fields.get("d") != "D", fields["t"], tags, refs, position
    )


def _unescape(text: str) -> str:
    return re.sub(r"%([0-9a-f]+)%", lambda found: chr(int(found[1], 16)), text)


def _extract(source: Path, folder: Path, coordinates: list[Any]) -> Path:
    """Schneidet die Region aus der Datei und lässt dabei alle Nutzerdaten weg."""
    if not source.is_file():
        raise ParkraumError(f"Historiendatei nicht gefunden: {source}")
    if next(_lines(["osmium", "fileinfo", "-g", "header.with_history", str(source)])) != "yes":
        raise ParkraumError(
            f"{source} ist keine OSM-Historie. Gebraucht wird eine Datei mit der Endung .osh.pbf"
        )
    target = folder / "region.osh.pbf"
    config = folder / "extract.json"
    entry = {"output": target.name, "output_format": WITHOUT_USERS, "multipolygon": coordinates}
    config.write_text(json.dumps({"directory": str(folder), "extracts": [entry]}), encoding="utf-8")
    options = ["--with-history", "--strategy=complete_ways", "--no-progress"]
    for _ in _lines(["osmium", "extract", *options, f"--config={config}", str(source)]):
        pass
    return target


def _states(extract: Path, start_year: int) -> tuple[list[State], date]:
    """Alle Straßen seit dem Startjahr und der Tag der letzten Änderung an einer Straße."""
    roads = ["osmium", "tags-filter", "--omit-referenced", "-f", OPL, str(extract), "w/highway"]
    ids, last = set(), ""
    for version in map(parse, _lines(roads)):
        last = max(last, version.time)
        if version.tags.get("highway") in ROAD_TYPES:
            ids.add(version.id)
    if not ids:
        raise ParkraumError("Die Historiendatei enthält in dieser Region keine Straßen.")
    # Auch Fassungen ohne highway: Sie beenden die vorige.
    rules, states = Rules(), []
    first = f"{start_year}-01-01T00:00:00Z"
    versions = map(parse, _lines(_by_id(extract, "w", ids)))
    for _, group in groupby(versions, attrgetter("id")):
        history = list(group)
        ends = [version.time for version in history[1:]] + [None]
        for version, end in zip(history, ends, strict=True):
            if not version.visible or (end is not None and end <= first):
                continue
            sides = rules.sides(version.tags)
            if sides is None:
                continue
            from_day = _next_day(max(version.time, first))
            to_day = _next_day(end) if end else None
            if from_day != to_day:
                states.append(
                    State(version.id, from_day, to_day, end or "9999", sides, version.refs)
                )
    return states, date.fromisoformat(last[:10])


def _next_day(time: str) -> date:
    """Der erste Tag, um dessen Mitternacht (UTC) eine Änderung schon gilt."""
    day = date.fromisoformat(time[:10])
    return day if time[11:] == "00:00:00Z" else date.fromordinal(day.toordinal() + 1)


def _positions(extract: Path, states: list[State]) -> dict[int, list[tuple[str, str, str]]]:
    """Alle Lagen der benutzten Punkte mit ihrem Zeitpunkt, älteste zuerst."""
    wanted = {ref for state in states for ref in state.refs}
    found: dict[int, list[tuple[str, str, str]]] = {}
    if wanted:
        # Ganz am Rand kann ein Punkt fehlen, osmium meldet das mit 1.
        for version in map(parse, _lines(_by_id(extract, "n", wanted), accept=(0, 1))):
            if version.position:
                found.setdefault(version.id, []).append((version.time, *version.position))
    return found


def _line(state: State, positions: dict[int, list[tuple[str, str, str]]]) -> str | None:
    """Verlauf der Straße am Ende der Fassung, als EWKT."""
    points = []
    for ref in state.refs:
        known = positions.get(ref)
        if known:
            _, x, y = next((entry for entry in reversed(known) if entry[0] < state.until), known[0])
            points.append(f"{x} {y}")
    return f"SRID=4326;LINESTRING({','.join(points)})" if len(points) > 1 else None


def _by_id(extract: Path, kind: str, ids: Iterable[int]) -> list[str]:
    listing = extract.with_name(f"{kind}.txt")
    listing.write_text("".join(f"{kind}{number}\n" for number in sorted(ids)), encoding="utf-8")
    return ["osmium", "getid", "--with-history", "-f", OPL, f"--id-file={listing}", str(extract)]


def _lines(command: list[str], accept: tuple[int, ...] = (0,)) -> Iterator[str]:
    """Startet osmium und liefert die Ausgabe Zeile für Zeile."""
    try:
        with subprocess.Popen(command, stdout=subprocess.PIPE, encoding="utf-8") as process:
            assert process.stdout is not None  # noqa: S101 - durch PIPE gesetzt
            for line in process.stdout:
                yield line.rstrip("\n")
    except FileNotFoundError as error:
        raise ParkraumError(
            "osmium ist nicht installiert. Im Container ist es enthalten, siehe README."
        ) from error
    if process.returncode not in accept:
        raise ParkraumError(
            f"osmium {command[1]} ist fehlgeschlagen, Meldung siehe oben."
            " Ohne Meldung reichte meist der Arbeitsspeicher nicht."
        )


def _months(start_year: int, last: date) -> list[date]:
    count = (last.year - start_year) * 12 + last.month
    return [date(start_year + month // 12, month % 12 + 1, 1) for month in range(count)]


def _load_parameters(conn: Connection, parameters: HistoryParameters) -> None:
    conn.execute("create table history_param (side_offset_m double precision)")
    conn.execute("insert into history_param values (%s)", (parameters.side_offset_m,))


def _summary(conn: Connection, region: str, parameters: HistoryParameters) -> dict[str, Any]:
    """Anteile je Gebiet. Fehlt einem Gebiet ein Tag, steht dort null."""
    rows = conn.execute(
        """
        select
            s.id, s.name, s.admin_level, h.day,
            100 * h.old_km / nullif(h.none_km + h.old_km + h.new_km, 0),
            100 * h.new_km / nullif(h.none_km + h.old_km + h.new_km, 0)
        from core.statistics as s
        inner join meta.history as h on s.id = h.place_id
        where %s = any(s.regions) and (s.admin_level is not null or s.name = %s)
        order by
            s.admin_level is not null, length(s.admin_level), s.admin_level, s.name, s.id, h.day
        """,
        (region, region),
    ).fetchall()
    days = sorted({row[3] for row in rows})
    areas, start = [], None
    for (place, name, level), group in groupby(rows, lambda row: row[:3]):
        values = {day: (old, new) for *_, day, old, new in group if old is not None}
        if level is None:
            start = begin([(day, float(sum(values[day]))) for day in sorted(values)], parameters)
        old, new = (
            [round(float(values[day][part]), 1) if day in values else None for day in days]
            for part in (0, 1)
        )
        areas.append({"id": place, "name": name, "admin_level": level, "old": old, "new": new})
    return {
        "attribution": ATTRIBUTION,
        "license": DATA_LICENSE,
        "begin": start.isoformat() if start else None,
        "days": [day.isoformat() for day in days],
        "areas": areas,
    }
