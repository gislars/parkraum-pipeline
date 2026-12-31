"""Doku und Code dürfen nicht auseinanderlaufen."""

import re
from pathlib import Path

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


def test_links_lead_somewhere():
    broken = []
    for path in DOCS:
        for link in re.findall(r"\]\((?!https?:)([^)]+)\)", path.read_text(encoding="utf-8")):
            file, _, anchor = link.partition("#")
            target = path.parent / file if file else path
            if not target.exists() or (anchor and anchor not in anchors(target)):
                broken.append((name_of(path), link))
    assert broken == []


def test_adrs_share_one_structure():
    """Regeln in docs/adr/README.md: feste Abschnitte, keine einzelnen OSM-Objekte."""
    allowed = r"Kontext (Messung )?Entscheidung Folgen( Verworfen)?"
    for path in (ROOT / "docs/adr").glob("0*.md"):
        text = path.read_text(encoding="utf-8")
        sections = " ".join(re.findall(r"^## (.+)$", text, re.MULTILINE))
        assert re.fullmatch(allowed, sections), name_of(path)
        assert not re.search(r"\b\d{8,}\b", text), name_of(path)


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


def test_names_exist_in_code():
    """Namen wie `context_m` in der Doku müssen im Code noch so heißen."""
    unknown = set()
    for path in CURRENT:
        text = path.read_text(encoding="utf-8")
        names = set(re.findall(r"`(?:\w+\.)*([a-z]+(?:_[a-z]+)+)`", text))
        unknown |= {(name_of(path), n) for n in names if not re.search(rf"\b{n}\b", SOURCE)}
    assert unknown == set()


def test_stages_are_described():
    text = (ROOT / "docs/architektur.md").read_text(encoding="utf-8")
    stages = [path.stem for path in sorted((SQL_DIR / "stages").glob("*.sql"))]
    assert re.findall(r"^\d+\. `(\w+)`", text, re.MULTILINE) == stages


def test_issue_codes_are_described():
    text = (ROOT / "docs/datenmodell.md").read_text(encoding="utf-8")
    described = re.findall(r"^\| `(\w+)`", text.partition("## api.tag_issue")[2], re.MULTILINE)
    lua = (ROOT / "src/parkraum/lua/parking.lua").read_text(encoding="utf-8")
    from_sql = {
        "area_beyond_width",
        "area_duplicated",
        "area_too_deep",
        "area_too_shallow",
        "area_without_road",
        "capacity_beyond_length",
        "capacity_differs",
        "car_sharing_without_space",
        "lane_too_narrow",
        "parking_beyond_width",
        "parking_on_lot",
        "separate_without_area",
        "stop_without_side",
        "street_name_mismatch",
    }
    codes = {*re.findall(r'code = "(\w+)"', lua), *from_sql}
    assert set(described) == codes
    site = (ROOT / "web/site/app.mjs").read_text(encoding="utf-8")
    listed = site.partition("const ISSUES = {")[2].partition("\n}")[0]
    assert set(re.findall(r"^  (\w+): \[", listed, re.MULTILINE)) == codes
    # Einen fertigen Tag trägt sonst jemand ein, nur damit der Hinweis verschwindet.
    assert not re.search(r"\w[=:]\w", re.sub(r"^  \w+: ", "", listed, flags=re.MULTILINE))
