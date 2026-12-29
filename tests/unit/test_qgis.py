"""QGIS-Stile der Downloads: gültig und mit denselben Bezeichnungen und Farben wie die Karte."""

import json
import re
from pathlib import Path
from xml.etree import ElementTree

import pytest

from parkraum.tools import EXPORT_LAYERS, NETWORK_LAYERS, QGIS_STYLES, map_colors, qgis_style

SITE = Path(__file__).parents[2] / "web" / "site"
STYLED = sorted({*EXPORT_LAYERS, *NETWORK_LAYERS.values()} - {"statistics"})


def test_every_map_layer_has_a_style():
    assert sorted(path.stem for path in QGIS_STYLES.glob("*.qml")) == STYLED
    assert qgis_style("statistics") is None


@pytest.mark.parametrize("layer", STYLED)
def test_style_takes_its_colors_from_the_website(layer):
    template = (QGIS_STYLES / f"{layer}.qml").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{6}", template)
    options = ElementTree.fromstring(qgis_style(layer)).iter("Option")  # noqa: S314
    values = [o.get("value") for o in options if o.get("name", "").endswith("color")]
    assert values
    for value in values:
        assert re.fullmatch(r"\d+,\d+,\d+,\d+", value)


def test_colors_are_filled_in_with_opacity():
    red, green, blue = bytes.fromhex(map_colors()["parking_lot"][1:])
    assert f'"{red},{green},{blue},153"' in qgis_style("parking_lot")
    assert f'"{red},{green},{blue},255"' in qgis_style("parking_lot")


def test_parking_rules_look_like_on_the_map():
    common = (SITE / "common.mjs").read_text(encoding="utf-8")
    block = common.partition("export const MANAGEMENT")[2]
    rules = re.findall(r"^    (\w+): \['([^']+)', (?:COLORS\.)?(\w+)\],$", block, re.MULTILINE)
    assert len(rules) == 6
    renderer = ElementTree.parse(QGIS_STYLES / "segment.qml").find("renderer-v2")  # noqa: S314
    symbols = {symbol.get("name"): symbol for symbol in renderer.find("symbols")}
    classes = {category.get("value"): category for category in renderer.find("categories")}
    for key, label, color in rules:
        category = classes["unknown" if key == "other" else key]
        assert category.get("label") == label
        used = {option.get("value") for option in symbols[category.get("symbol")].iter("Option")}
        assert "{dark}" in used if color == "DASHED" else f"{{{color}}}" in used


@pytest.mark.parametrize(("layer", "share"), [("street_section", 1), ("street_section_side", 0.5)])
def test_density_classes_are_the_same_as_on_the_map(layer, share):
    """Auf einer Straßenseite gelten die halben Grenzen."""
    text = (SITE / "density.mjs").read_text(encoding="utf-8")
    settings = json.loads(text.rpartition("export default")[2])
    root = ElementTree.parse(QGIS_STYLES / f"{layer}.qml")  # noqa: S314
    filters = [rule.get("filter") for rule in root.iter("rule")]
    assert all(f'"coverage_percent" < {settings["min_coverage"]}' in each for each in filters)
    limits = [float(limit) for each in filters for limit in re.findall(r" < ([\d.]+)$", each)]
    expected = [each["below"] * share for each in settings["classes"] if each["below"]]
    assert limits == [*expected, settings["min_coverage"]]
    colors = {option.get("value") for option in root.iter("Option")}
    assert {f"{{scale_{each['color']}}}" for each in settings["classes"]} <= colors
