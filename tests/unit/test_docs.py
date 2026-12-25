"""Doku und Code dürfen nicht auseinanderlaufen."""

import re
from pathlib import Path

import pytest

from parkraum.database import SQL_DIR

ROOT = Path(__file__).parents[2]
DOCS = [*ROOT.glob("[!.]*.md"), *(ROOT / "docs").rglob("*.md")]
DOCS = [path for path in DOCS if path.name != "CLAUDE.local.md"]
# ADRs und Changelog halten einen früheren Stand fest, die Migration nennt auch alte Namen.
HISTORY = {"CHANGELOG.md", "migration.md"}
CURRENT = [path for path in DOCS if path.parent.name != "adr" and path.name not in HISTORY]
SOURCE = "\n".join(
    path.read_text(encoding="utf-8")
    for path in [*(ROOT / "src").rglob("*.*"), *ROOT.glob("compose*.yaml")]
    if path.suffix in {".py", ".sql", ".lua", ".toml", ".yaml"}
)


def name_of(path):
    return str(path.relative_to(ROOT))


def anchors(path):
    """Sprungmarken der Überschriften, wie GitHub sie bildet."""
    headings = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-") for text in headings}


@pytest.mark.parametrize("path", DOCS, ids=name_of)
def test_links_lead_somewhere(path):
    broken = []
    for link in re.findall(r"\]\((?!https?:)([^)]+)\)", path.read_text(encoding="utf-8")):
        file, _, anchor = link.partition("#")
        target = path.parent / file if file else path
        if not target.exists() or (anchor and anchor not in anchors(target)):
            broken.append(link)
    assert broken == []


def test_make_targets_exist():
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-z]+):.*## ", makefile, re.MULTILINE))
    for path in CURRENT:
        used = re.findall(r"(?:`|^)make ([a-z]+)", path.read_text(encoding="utf-8"), re.MULTILINE)
        assert set(used) <= targets, name_of(path)


def test_commands_exist():
    cli = (ROOT / "src/parkraum/cli.py").read_text(encoding="utf-8")
    commands = set(re.findall(r"^def (\w+?)(?:_command)?\(", cli, re.MULTILINE)) | {"region"}
    for path in CURRENT:
        used = re.findall(r"`parkraum ([a-z]+)", path.read_text(encoding="utf-8"))
        assert set(used) <= commands, name_of(path)


@pytest.mark.parametrize("path", CURRENT, ids=name_of)
def test_names_exist_in_code(path):
    """Namen wie `context_m` in der Doku müssen im Code noch so heißen."""
    names = set(re.findall(r"`(?:\w+\.)*([a-z]+(?:_[a-z]+)+)`", path.read_text(encoding="utf-8")))
    assert {name for name in names if not re.search(rf"\b{name}\b", SOURCE)} == set()


def test_stages_are_described():
    text = (ROOT / "docs/architektur.md").read_text(encoding="utf-8")
    stages = [path.stem for path in sorted((SQL_DIR / "stages").glob("*.sql"))]
    assert re.findall(r"^\d+\. `(\w+)`", text, re.MULTILINE) == stages


def test_issue_codes_are_described():
    text = (ROOT / "docs/datenmodell.md").read_text(encoding="utf-8")
    described = re.findall(r"^\| `(\w+)`", text.partition("## api.tag_issue")[2], re.MULTILINE)
    lua = (ROOT / "src/parkraum/lua/parking.lua").read_text(encoding="utf-8")
    from_sql = {
        "area_without_road",
        "car_sharing_without_space",
        "charging_without_space",
        "lane_too_narrow",
        "stop_without_side",
    }
    codes = {*re.findall(r'code = "(\w+)"', lua), *from_sql}
    assert set(described) == codes


def test_changelog_starts_with_unreleased_changes():
    """Neue Einträge brauchen immer einen Platz, auch direkt nach einer Veröffentlichung."""
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", text, re.MULTILINE)[0] == "Unveröffentlicht"
