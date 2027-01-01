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
    "junction_clearance_cycle_track_m",
    "junction_reach_m",
    "min_driveway_radius_m",
    "area_reach_m",
    "area_tie_m",
    "area_name_reach_m",
    "area_straight_m",
    "area_straight_share",
    "area_turn_min_cosine",
    "area_kerb_share",
    "area_row_min_depth",
    "area_row_max_depth",
    "area_notch_share",
    "area_end_share",
    "area_gap_min_m",
    "area_gap_max_m",
    "area_min_depth_m",
    "area_slant_max",
    "area_slant_min_gain",
    "area_shallow_share",
    "area_max_depth_m",
    "area_single_depth_m",
    "area_single_length_m",
    "area_angle_deg",
    "area_angle_min_deg",
    "area_angle_max_deg",
    "area_angle_edge_share",
    "area_overlap_share",
    "area_parts_share",
    "area_assumed_max_m",
    "area_parallel_max_m",
    "area_beyond_share",
    "area_centred_share",
    "separate_gap_m",
    "separate_min_m",
    "point_reach_m",
    "straight_min_cosine",
    "opposite_min_cosine",
    "split_min_cosine",
    "split_reach_m",
    "double_row_depth",
    "turning_circle_radius_m",
    "turning_loop_radius_m",
    "stop_clearance_m",
    "stop_reach_m",
    "stop_hint_reach_m",
    "platform_kerb_m",
    "obstacle_reach_m",
    "facility_reach_m",
    "obstacle_margin_m",
    "stand_width_m",
    "stand_capacity",
    "max_stands",
    "street_max_capacity",
    "capacity_max_crowding",
    "capacity_min_difference",
    "capacity_min_space",
    "capacity_max_space",
    "capacity_row_min",
    "capacity_row_max_space",
    "capacity_min_depth_m",
    "min_lane_m",
    "car_sharing_reach_m",
    "charging_reach_m",
    "charging_capacity",
    "charging_max_capacity",
    "lot_road_m",
    "lot_small_m2",
    "lot_medium_m2",
    "lot_mapped_share",
    "lot_overlap_share",
    "lot_side_reach_m",
    "lot_side_share",
    "statistics_min_cover",
    "statistics_min_coverage",
    "cutout_width_m",
    "remnant_gap_m",
    "label_offset_m",
    "network_context_m",
    "network_connector_m",
    "network_junction_m",
    "network_median_m",
    "network_lane_min_m",
    "carriageway_gap_m",
    "carriageway_beside_share",
    "context_m",
)
ORIENTATIONS = ("parallel", "diagonal", "perpendicular")
AREA_SPACES = (*ORIENTATIONS, "disabled")
LOT_KINDS = (
    "surface_small",
    "surface_medium",
    "surface_large",
    "rooftop",
    "multi_storey",
    "underground",
    "garage",
    "carport",
)
HISTORY_KEYS = ("start_year", "rise_points", "lead_months", "min_years", "side_offset_m")
VEHICLE_KEYS = ("spacing_m", "footprint_m", "angle_deg", "depth_m")


@dataclass(frozen=True)
class HistoryParameters:
    """Zeitraum des Verlaufs. Ohne Einfluss auf Stellplätze, löst keine neue Berechnung aus."""

    start_year: int
    rise_points: float
    lead_months: int
    min_years: int
    side_offset_m: float


@dataclass(frozen=True)
class Parameters:
    """Geprüfte Parameter, bereit zum Laden in die Datenbank."""

    general: tuple[float, ...]
    road_widths: dict[str, float]
    vehicles: dict[str, tuple[float, ...]]
    crossing_radii: dict[str, float]
    obstacle_radii: dict[str, float]
    strip_widths: dict[str, float]
    carriageway_shares: dict[str, float]
    lot_spaces: dict[str, float]
    disabled_spaces: dict[str, float]
    area_spaces: dict[str, float]
    history: HistoryParameters


def load_parameters(path: Path = DEFAULT_PARAMETERS) -> Parameters:
    """Lädt die Parameter und meldet fehlende oder ungültige Werte verständlich."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ParkraumError(f"Parameterdatei nicht lesbar: {path}") from error
    except tomllib.TOMLDecodeError as error:
        raise ParkraumError(f"Parameterdatei {path} ist kein gültiges TOML: {error}") from error

    widths = _named_numbers(data, "road_width_m")
    obstacle_radii = _named_numbers(data, "obstacle_radius_m")
    for section, values in (("road_width_m", widths), ("obstacle_radius_m", obstacle_radii)):
        if "default" not in values:
            raise ParkraumError(f"Parameter fehlt: {section}.default")
    vehicles = {
        name: _numbers(_table(_table(data, "vehicle"), name), VEHICLE_KEYS, f"vehicle.{name}")
        for name in _table(data, "vehicle")
    }
    start_year, rise_points, lead_months, min_years, side_offset_m = _numbers(
        _table(data, "history"), HISTORY_KEYS, "history"
    )
    return Parameters(
        general=_numbers(_table(data, "general"), GENERAL_KEYS, "general"),
        road_widths=widths,
        vehicles=vehicles,
        crossing_radii=_named_numbers(data, "crossing_radius_m"),
        obstacle_radii=obstacle_radii,
        strip_widths=_named_numbers(data, "strip_width_m"),
        carriageway_shares=_named_numbers(data, "carriageway_share"),
        lot_spaces=_required_numbers(data, "lot_space_m2", LOT_KINDS),
        disabled_spaces=_required_numbers(data, "disabled_space_m", ORIENTATIONS),
        area_spaces=_required_numbers(data, "area_space_m", AREA_SPACES),
        history=HistoryParameters(
            int(start_year), rise_points, int(lead_months), int(min_years), side_offset_m
        ),
    )


def _named_numbers(data: dict[str, Any], section: str) -> dict[str, float]:
    table = _table(data, section)
    return dict(zip(table, _numbers(table, tuple(table), section), strict=True))


def _required_numbers(
    data: dict[str, Any], section: str, keys: tuple[str, ...]
) -> dict[str, float]:
    return dict(zip(keys, _numbers(_table(data, section), keys, section), strict=True))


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
