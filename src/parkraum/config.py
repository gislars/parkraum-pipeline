"""Liest die fachlichen Parameter aus der TOML-Datei."""

import tomllib
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from parkraum.errors import ParkraumError

DEFAULT_PARAMETERS = Path(str(files("parkraum") / "parameters.toml"))

GENERAL_KEYS = (
    "min_segment_m",
    "junction_clearance_m",
    "junction_reach_m",
    "min_driveway_radius_m",
    "area_reach_m",
    "double_row_depth",
    "context_m",
)
VEHICLE_KEYS = ("spacing_m", "footprint_m", "angle_deg")


@dataclass(frozen=True)
class Parameters:
    """Geprüfte Parameter, bereit zum Laden in die Datenbank."""

    general: tuple[float, ...]
    road_widths: dict[str, float]
    vehicles: dict[str, tuple[float, ...]]
    crossing_radii: dict[str, float]
    strip_widths: dict[str, float]
    carriageway_shares: dict[str, float]


def load_parameters(path: Path = DEFAULT_PARAMETERS) -> Parameters:
    """Lädt die Parameter und meldet fehlende oder ungültige Werte verständlich."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ParkraumError(f"Parameterdatei nicht lesbar: {path}") from error
    except tomllib.TOMLDecodeError as error:
        raise ParkraumError(f"Parameterdatei {path} ist kein gültiges TOML: {error}") from error

    widths = _named_numbers(data, "road_width_m")
    if "default" not in widths:
        raise ParkraumError("Parameter fehlt: road_width_m.default")
    vehicles = {
        name: _numbers(_table(_table(data, "vehicle"), name), VEHICLE_KEYS, f"vehicle.{name}")
        for name in _table(data, "vehicle")
    }
    return Parameters(
        general=_numbers(_table(data, "general"), GENERAL_KEYS, "general"),
        road_widths=widths,
        vehicles=vehicles,
        crossing_radii=_named_numbers(data, "crossing_radius_m"),
        strip_widths=_named_numbers(data, "strip_width_m"),
        carriageway_shares=_named_numbers(data, "carriageway_share"),
    )


def _named_numbers(data: dict[str, Any], section: str) -> dict[str, float]:
    table = _table(data, section)
    return dict(zip(table, _numbers(table, tuple(table), section), strict=True))


def _table(data: dict[str, Any], name: str) -> dict[str, Any]:
    table = data.get(name)
    if not isinstance(table, dict):
        raise ParkraumError(f"Abschnitt fehlt in der Parameterdatei: {name}")
    return table


def _numbers(table: dict[str, Any], keys: tuple[str, ...], section: str) -> tuple[float, ...]:
    values = []
    for key in keys:
        value = table.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
            raise ParkraumError(f"Parameter fehlt oder ist keine Zahl ab 0: {section}.{key}")
        values.append(value)
    return tuple(values)
