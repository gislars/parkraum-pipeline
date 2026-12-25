"""Sagt dem Webserver, welche gespeicherten Kacheln veraltet sind (ADR 0023).

Im Verzeichnis `.tile-version` zeigt der Link `current` auf den gültigen Stand. Darin liegt je
geänderter Kachel ein Link `<z>/<x>/<y>`, dessen Ziel nur eine Kennung ist. Links lassen sich in
einem Schritt austauschen und belegen keinen Datenblock. Ohne Webserver passiert nichts.
"""

import fcntl
import os
import shutil
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from urllib.request import urlopen

from parkraum.errors import ParkraumError

DIRECTORY = ".tile-version"
CURRENT = "current"
STATISTICS = "statistics"
TIMEOUT_SECONDS = 5


def prepare() -> None:
    """Legt einen Stand an, falls es noch keinen gibt."""
    with _locked() as directory:
        if directory and not (directory / CURRENT).is_dir():
            _switch(directory)


def renew() -> None:
    """Macht alle Kacheln ungültig, etwa nach neuen Spalten."""
    if url := os.environ.get("TILE_CATALOG_URL"):
        # Neue Spalten kennt der Kachelserver erst, wenn er sein Verzeichnis neu liest. Läuft er
        # gerade nicht, liest er es beim Start.
        with suppress(OSError):
            urlopen(url, timeout=TIMEOUT_SECONDS).close()  # noqa: S310 - Adresse aus compose.yaml
    with _locked() as directory:
        if directory:
            _switch(directory)


def mark(tiles: Iterable[tuple[int, int, int]]) -> None:
    """Macht einzelne Kacheln ungültig. Aufrufen, sobald ihr Ergebnis veröffentlicht ist."""
    _mark("/".join(map(str, tile)) for tile in tiles)


def mark_statistics() -> None:
    """Macht die Kacheln mit Kennzahlen ungültig."""
    _mark([STATISTICS])


def _mark(names: Iterable[str]) -> None:
    with _locked() as directory:
        if directory is None:
            return
        if not (directory / CURRENT).is_dir():
            _switch(directory)
        base = directory / (directory / CURRENT).readlink()
        version = str(time.time_ns())
        for name in names:
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            _link(path, version, directory)


def _switch(directory: Path) -> None:
    version = directory / str(time.time_ns())
    version.mkdir()
    _link(directory / CURRENT, version.name, directory)
    for old in directory.iterdir():
        if old.name not in {version.name, CURRENT}:
            shutil.rmtree(old)


def _link(path: Path, target: str, directory: Path) -> None:
    new = directory / "next"
    new.unlink(missing_ok=True)
    new.symlink_to(target)
    new.replace(path)


@contextmanager
def _locked() -> Iterator[Path | None]:
    """Das Verzeichnis, für andere Läufe gesperrt, oder None ohne Webserver."""
    if not (target := os.environ.get("TILE_VERSION_DIR")):
        yield None
        return
    directory = Path(target) / DIRECTORY
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handle = os.open(directory, os.O_RDONLY)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield directory
        finally:
            os.close(handle)
    except OSError as error:
        raise ParkraumError(
            f"Das Ergebnis ist veröffentlicht, die Karte zeigt aber noch alte Kacheln: {error}"
        ) from error
