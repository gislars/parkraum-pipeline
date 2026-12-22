"""Baut kleine OSM-Dateien aus Koordinaten in Metern."""

from itertools import count
from pathlib import Path
from xml.etree import ElementTree as ET

# Auf dem Mittelmeridian von UTM 33 ist Osten genau +x und Norden genau +y.
LON, LAT = 15.0, 52.5
METERS_PER_DEGREE_LON, METERS_PER_DEGREE_LAT = 67_910, 111_278


class OsmFile:
    def __init__(self) -> None:
        self._nodes: dict[tuple[float, float], tuple[int, dict[str, str]]] = {}
        self._ways: list[tuple[int, list[int], dict[str, str]]] = []
        self._ids = count(1)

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

    def write(self, path: Path) -> Path:
        root = ET.Element("osm", version="0.6")
        for (x, y), (node_id, tags) in sorted(self._nodes.items(), key=lambda item: item[1][0]):
            node = ET.SubElement(
                root,
                "node",
                id=str(node_id),
                version="1",
                lon=f"{LON + x / METERS_PER_DEGREE_LON:.7f}",
                lat=f"{LAT + y / METERS_PER_DEGREE_LAT:.7f}",
            )
            _add_tags(node, tags)
        for way_id, refs, tags in self._ways:
            way = ET.SubElement(root, "way", id=str(way_id), version="1")
            for ref in refs:
                ET.SubElement(way, "nd", ref=str(ref))
            _add_tags(way, tags)
        ET.ElementTree(root).write(path)
        return path


def _add_tags(element: ET.Element, tags: dict[str, str]) -> None:
    for key, value in tags.items():
        ET.SubElement(element, "tag", k=key, v=value)
