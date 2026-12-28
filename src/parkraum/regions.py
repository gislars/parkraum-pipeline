"""Regionen: Grenzen, innerhalb derer gerechnet und aktualisiert wird."""

import json
import re
from pathlib import Path

import psycopg
from psycopg import sql

from parkraum import tile_version
from parkraum.database import (
    LOCK_RESULT,
    SQL_DIR,
    Connection,
    execute,
    has_raw_data,
    is_set_up,
    lock,
    require_raw_data,
    setup,
)
from parkraum.errors import ParkraumError

# Je Region gespeichert, siehe sql/network (ADR 0037)
NETWORK_TABLES = (
    "street_section",
    "street_section_side",
    "network_edge",
    "network_node",
    "network_strip",
)
_INSERT = """
    insert into meta.region (name, source, geom)
    select %s, %s, st_multi(st_collectionextract(st_makevalid(st_unaryunion(g.geom)), 3))
    from ({}) as g (geom)
    where not st_isempty(st_collectionextract(st_makevalid(g.geom), 3))
"""


def add_relation(conn: Connection, name: str, relation_id: int) -> int:
    """Region aus einer Verwaltungsgrenze im OSM-Bestand; liefert die neuen Kacheln."""
    return _add(
        conn,
        name,
        f"relation {relation_id}",
        "select geom from osm.boundary where relation_id = %s",
        (relation_id,),
        f"Relation {relation_id} ist keine vollständige Verwaltungsgrenze im importierten Bestand."
        " Suchen mit: parkraum region search NAME",
    )


def add_geojson(conn: Connection, name: str, path: Path) -> int:
    """Region aus allen Flächen einer GeoJSON-Datei."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        features = document.get("features", [document])
        geometries = [json.dumps(feature.get("geometry", feature)) for feature in features]
    except (OSError, ValueError, AttributeError, TypeError) as error:
        raise ParkraumError(f"{path} ist keine lesbare GeoJSON-Datei: {error}") from error
    return _add(
        conn,
        name,
        path.name,
        "select st_collect(st_transform(st_setsrid(st_geomfromgeojson(part), 4326), 3857))"
        " from unnest(%s::text[]) as part",
        (geometries,),
        f"{path} enthält keine Fläche.",
    )


def add_bbox(conn: Connection, name: str, bbox: str) -> int:
    """Region aus einem Rechteck „West,Süd,Ost,Nord“ in Grad."""
    try:
        west, south, east, north = (float(value) for value in bbox.split(","))
    except ValueError as error:
        raise ParkraumError(
            "Rechteck bitte als West,Süd,Ost,Nord angeben, z. B. 13.41,52.47,13.46,52.495"
        ) from error
    return _add(
        conn,
        name,
        f"bbox {bbox}",
        "select st_transform(st_makeenvelope(%s, %s, %s, %s, 4326), 3857)",
        (west, south, east, north),
        "Das Rechteck hat keine Fläche.",
    )


def _add(  # noqa: PLR0913, PLR0917 - kleine Hilfsfunktion für drei Quellen
    conn: Connection, name: str, source: str, query: str, values: tuple[object, ...], empty: str
) -> int:
    if not re.fullmatch(r"[a-z0-9_-]+", name):
        raise ParkraumError("Namen bitte nur aus a-z, 0-9, - und _ bilden, z. B. luebeck")
    setup(conn)
    require_raw_data(conn)
    try:
        with conn.transaction():
            added = conn.execute(
                _INSERT.format(query) + " returning 1",
                (name, source, *values),
            ).fetchone()
            if added is None:
                raise ParkraumError(empty)
            conn.execute(
                "insert into meta.region_part (region, geom)"
                " select name, st_subdivide(geom, 128) from meta.region where name = %s",
                (name,),
            )
            queued = enqueue_missing(conn)
        tile_version.mark_statistics()
        return queued
    except psycopg.errors.UniqueViolation as error:
        raise ParkraumError(f"Die Region {name} gibt es schon.") from error
    except (psycopg.errors.InternalError_, psycopg.errors.DataError) as error:
        raise ParkraumError(f"Die Grenze ist nicht verwendbar: {error}") from error


def enqueue_missing(conn: Connection) -> int:
    """Stellt Kacheln in die Warteschlange, die in den Regionen noch fehlen."""
    return execute(conn, SQL_DIR / "queue" / "enqueue_missing.sql").rowcount


def remove(conn: Connection, name: str) -> None:
    """Löscht die Region und Ergebnisse, die keine andere Region braucht."""
    setup(conn)
    require_raw_data(conn)
    busy = "Gerade wird gerechnet. Bitte danach erneut versuchen."
    with lock(conn, LOCK_RESULT, busy), conn.transaction():
        if conn.execute("delete from meta.region where name = %s", (name,)).rowcount == 0:
            raise ParkraumError(f"Die Region {name} gibt es nicht.")
        conn.execute("delete from meta.history where place_id = %s", (f"region/{name}",))
        execute(conn, SQL_DIR / "queue" / "prune.sql")
        for table in NETWORK_TABLES:
            # Ein Ergebnis aus einer älteren Version kennt das Straßennetz noch nicht.
            if conn.execute("select to_regclass(%s)", (f"core.{table}",)).fetchone() != (None,):
                conn.execute(
                    sql.SQL("delete from core.{} where region = %s").format(sql.Identifier(table)),
                    (name,),
                )
    tile_version.renew()


def listing(conn: Connection) -> list[tuple[str, str, int, int, int]]:
    """Name, Herkunft und Zahl der fertigen, wartenden und gescheiterten Kacheln."""
    if not is_set_up(conn):
        return []
    return conn.execute(
        """
        select r.name, r.source,
            count(c.x) filter (where c.queued_at is null and c.error is null),
            count(c.x) filter (where c.queued_at is not null),
            count(c.x) filter (where c.error is not null)
        from meta.region as r
        left join meta.cell as c on exists (
            select 1 from meta.region_part as p
            where p.region = r.name and st_intersects(p.geom, st_tileenvelope(15, c.x, c.y))
        )
        group by r.name order by r.name
        """
    ).fetchall()


def search(conn: Connection, text: str) -> list[tuple[int, str, str]]:
    """Verwaltungsgrenzen im Bestand, deren Name den Text enthält."""
    if not has_raw_data(conn):
        raise ParkraumError("Es sind noch keine Daten da. Zuerst `parkraum import` ausführen.")
    return conn.execute(
        "select relation_id, name, coalesce(admin_level, '?') from osm.boundary"
        " where strpos(lower(name), lower(%s)) > 0 order by admin_level, name limit 20",
        (text,),
    ).fetchall()
