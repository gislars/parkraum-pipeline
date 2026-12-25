"""Kennung, mit der gespeicherte Kacheln ungültig werden (ADR 0023)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from parkraum import tile_version
from parkraum.errors import ParkraumError


@pytest.fixture
def directory(monkeypatch, tmp_path):
    monkeypatch.setenv("TILE_VERSION_DIR", str(tmp_path / "downloads"))
    monkeypatch.delenv("TILE_CATALOG_URL", raising=False)
    return tmp_path / "downloads" / tile_version.DIRECTORY


def current(directory):
    return (directory / "current").resolve(strict=True).name


def marker(directory, name):
    return str((directory / "current" / name).readlink())


def test_only_named_tiles_get_a_new_version(directory):
    tile_version.mark([(15, 1, 2), (15, 1, 3)])
    base, first, other = (
        current(directory),
        marker(directory, "15/1/2"),
        marker(directory, "15/1/3"),
    )
    tile_version.mark([(15, 1, 2)])
    assert current(directory) == base
    assert marker(directory, "15/1/2") != first
    assert marker(directory, "15/1/3") == other


def test_renewing_forgets_single_tiles(directory):
    tile_version.mark([(15, 1, 2)])
    base = current(directory)
    tile_version.renew()
    assert current(directory) != base
    assert {path.name for path in directory.iterdir()} == {"current", current(directory)}
    assert list((directory / "current").iterdir()) == []


def test_prepare_keeps_an_existing_version(directory):
    tile_version.prepare()
    base = current(directory)
    tile_version.prepare()
    assert current(directory) == base


def test_parallel_runs_leave_a_valid_version(directory):
    def work(number):
        tile_version.mark([(15, number, 1)])
        if number % 10 == 0:
            tile_version.renew()

    with ThreadPoolExecutor(8) as executor:
        list(executor.map(work, range(40)))
    assert {path.name for path in directory.iterdir()} == {"current", current(directory)}


def test_missing_tile_server_does_not_matter(directory, monkeypatch):
    monkeypatch.setenv("TILE_CATALOG_URL", "http://127.0.0.1:1/index.json")
    tile_version.renew()
    assert current(directory)


def test_without_web_server_nothing_is_written(monkeypatch, tmp_path):
    monkeypatch.delenv("TILE_VERSION_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    tile_version.renew()
    tile_version.mark([(1, 0, 0)])
    assert list(tmp_path.iterdir()) == []


def test_unwritable_directory_is_explained(monkeypatch, tmp_path):
    (tmp_path / "file").touch()
    monkeypatch.setenv("TILE_VERSION_DIR", str(tmp_path / "file"))
    with pytest.raises(ParkraumError, match="alte Kacheln"):
        tile_version.renew()
