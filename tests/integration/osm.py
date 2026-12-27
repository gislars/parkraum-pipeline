"""Baut kleine OSM-Dateien aus Koordinaten in Metern."""

import gzip
from collections.abc import Iterable
from itertools import count
from math import cos, radians
from pathlib import Path
from xml.etree import ElementTree as ET

# Auf dem Mittelmeridian von UTM 33 ist Osten genau +x und Norden genau +y.
LON, LAT = 15.0, 52.5
METERS_PER_DEGREE_LON, METERS_PER_DEGREE_LAT = 67_910, 111_278


TIMESTAMP = "2026-01-01T12:00:00Z"
MISSING_WAY = 999_999

Objects = dict[tuple[str, int], ET.Element]


class OsmFile:
    """`east` und `north` verschieben alles, damit mehrere Netze nebeneinander passen."""

    def __init__(self, east: float = 0, north: float = 0, first_id: int = 1) -> None:
        self.latitude = LAT + north / METERS_PER_DEGREE_LAT
        shrink = cos(radians(self.latitude)) / cos(radians(LAT))
        self._meters_per_degree_lon = METERS_PER_DEGREE_LON * shrink
        self.longitude = LON + east / self._meters_per_degree_lon
        self._nodes: dict[tuple[float, float], tuple[int, dict[str, str]]] = {}
        self._ways: list[tuple[int, list[int], dict[str, str]]] = []
        self._boundaries: dict[int, tuple[list[int], dict[str, str]]] = {}
        self.first_id = first_id
        self._ids = count(first_id)

    def node(self, point: tuple[float, float], **tags: str) -> int:
        """Gleiche Koordinaten ergeben denselben Knoten, wie bei verbundenen Straßen."""
        if point not in self._nodes:
            self._nodes[point] = (next(self._ids), {})
        node_id, known = self._nodes[point]
        known.update(tags)
        return node_id

    def way(self, *points: tuple[float, float], **tags: str) -> int:
        way_id = next(self._ids)
        tags = {"highway": "residential", **{k.replace("__", ":"): v for k, v in tags.items()}}
        self._ways.append((way_id, [self.node(point) for point in points], tags))
        return way_id

    def area(self, x: float, y: float, length: float, depth: float, **tags: str | None) -> int:
        """Rechteckige Parkfläche, (x, y) ist die südwestliche Ecke."""
        corners = (x, y), (x + length, y), (x + length, y + depth), (x, y + depth)
        return self.polygon(*corners, **tags)

    def polygon(self, *corners: tuple[float, float], **tags: str | None) -> int:
        """Parkfläche mit beliebigem Umriss, `None` lässt einen der üblichen Tags weg."""
        way_id = next(self._ids)
        usual = {"amenity": "parking", "parking": "street_side", "orientation": "parallel"}
        tags = {key: value for key, value in (usual | tags).items() if value is not None}
        self._ways.append((way_id, [self.node(point) for point in (*corners, corners[0])], tags))
        return way_id

    def boundary(
        self, name: str, *points: tuple[float, float], missing: bool = False, **tags: str
    ) -> int:
        """Verwaltungsgrenze mit geschlossenem Umriss, bei `missing` fehlt ein weiterer Way."""
        outline = next(self._ids)
        self._ways.append((outline, [self.node(p) for p in (*points, points[0])], {}))
        relation_id = next(self._ids)
        self._boundaries[relation_id] = (
            [outline, *([MISSING_WAY] if missing else [])],
            {"name": name, **tags},
        )
        return relation_id

    def tag(self, way_id: int, **tags: str) -> None:
        """Ergänzt oder ändert Tags eines Ways."""
        for known_id, _, known in self._ways:
            if known_id == way_id:
                known.update({key.replace("__", ":"): value for key, value in tags.items()})

    def delete(self, way_id: int) -> None:
        self._ways = [way for way in self._ways if way[0] != way_id]

    def move(self, point: tuple[float, float], target: tuple[float, float]) -> None:
        """Verschiebt einen Knoten samt allen Ways, die ihn benutzen."""
        self._nodes[target] = self._nodes.pop(point)

    def objects(self) -> Objects:
        found: Objects = {}
        for (x, y), (node_id, tags) in sorted(self._nodes.items(), key=lambda item: item[1][0]):
            node = ET.Element(
                "node",
                id=str(node_id),
                version="1",
                timestamp=TIMESTAMP,
                lon=f"{self.longitude + x / self._meters_per_degree_lon:.7f}",
                lat=f"{self.latitude + y / METERS_PER_DEGREE_LAT:.7f}",
            )
            _add_tags(node, tags)
            found["node", node_id] = node
        for way_id, refs, tags in sorted(self._ways, key=lambda way: way[0]):
            way = ET.Element("way", id=str(way_id), version="1", timestamp=TIMESTAMP)
            for ref in refs:
                ET.SubElement(way, "nd", ref=str(ref))
            _add_tags(way, tags)
            found["way", way_id] = way
        for relation_id, (outlines, tags) in self._boundaries.items():
            relation = ET.Element("relation", id=str(relation_id), version="1", timestamp=TIMESTAMP)
            for ref in outlines:
                ET.SubElement(relation, "member", type="way", ref=str(ref), role="outer")
            _add_tags(relation, {"type": "boundary", "boundary": "administrative", **tags})
            found["relation", relation_id] = relation
        return found

    def write(self, path: Path) -> Path:
        return write_together([self], path)

    def write_changes(self, before: Objects, path: Path) -> Path:
        """Diff gegenüber einem früheren Stand, wie ihn ein OSM-Server liefert."""
        after = self.objects()
        root = ET.Element("osmChange", version="0.6")
        for key, element in after.items():
            if key not in before:
                ET.SubElement(root, "create").append(element)
            elif ET.tostring(element) != ET.tostring(before[key]):
                element.set("version", "2")
                ET.SubElement(root, "modify").append(element)
        for key, element in reversed(before.items()):
            if key not in after:
                ET.SubElement(root, "delete").append(element)
        with gzip.open(path, "wb") as file:
            ET.ElementTree(root).write(file)
        return path


def write_together(files: Iterable[OsmFile], path: Path) -> Path:
    """Mehrere Netze in einer Datei, nach Knoten, Ways und Relationen geordnet."""
    root = ET.Element("osm", version="0.6")
    for objects in [file.objects() for file in files]:
        root.extend(objects.values())
    order = ["node", "way", "relation"]
    root[:] = sorted(root, key=lambda element: order.index(element.tag))
    ET.ElementTree(root).write(path)
    return path


def _add_tags(element: ET.Element, tags: dict[str, str]) -> None:
    for key, value in tags.items():
        ET.SubElement(element, "tag", k=key, v=value)
