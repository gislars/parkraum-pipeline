import pytest

from parkraum.config import DEFAULT_PARAMETERS, load_parameters
from parkraum.errors import ParkraumError


def test_default_parameters_are_complete():
    parameters = load_parameters()
    assert set(parameters.vehicles) == {"parallel", "diagonal", "perpendicular"}
    assert parameters.road_widths["default"] > 0


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("min_segment_m = 1.7", "", "general.min_segment_m"),
        ("spacing_m = 5.2", 'spacing_m = "weit"', "vehicle.parallel.spacing_m"),
        ("zebra = 4.5", "zebra = -1", "crossing_radius_m.zebra"),
        ("default = 11", "", "road_width_m.default"),
        ("default = 0.5", "", "obstacle_radius_m.default"),
        ("garage = 16.8", "", "lot_space_m2.garage"),
        ("diagonal = 4.95", "", "disabled_space_m.diagonal"),
        ("[crossing_radius_m]", "[anderes]", "crossing_radius_m"),
        ("[general]", "[general", "kein gültiges TOML"),
    ],
)
def test_invalid_parameters_name_the_problem(tmp_path, old, new, message):
    path = tmp_path / "parameters.toml"
    path.write_text(DEFAULT_PARAMETERS.read_text(encoding="utf-8").replace(old, new, 1))
    with pytest.raises(ParkraumError, match=message):
        load_parameters(path)


def test_missing_file(tmp_path):
    with pytest.raises(ParkraumError, match="nicht lesbar"):
        load_parameters(tmp_path / "fehlt.toml")
