"""Verbrauch von Containern und Netzwerk aus einem nachgebauten /sys."""

import socket

import pytest

from parkraum import metrics, system

NUMBER = "0a108ccc7cbe"


@pytest.fixture(autouse=True)
def names(monkeypatch):
    system.container_name.cache_clear()

    def resolve(number):
        if number != NUMBER:
            raise socket.gaierror
        return "172.18.0.2"

    monkeypatch.setattr(system.socket, "gethostbyname", resolve)
    host = ("parkraum-pipeline-web-1.parkraum-pipeline_default", [], [])
    monkeypatch.setattr(system.socket, "gethostbyaddr", lambda _: host)
    yield
    system.container_name.cache_clear()


def add(root, number, limit="max"):
    directory = root / f"fs/cgroup/system.slice/docker-{number}{'0' * 52}.scope"
    directory.mkdir(parents=True)
    (directory / "memory.current").write_text("1000\n")
    (directory / "memory.max").write_text(f"{limit}\n")
    (directory / "memory.stat").write_text("anon 700\ninactive_file 300\n")
    (directory / "cpu.stat").write_text("usage_usec 2500000\nuser_usec 1\n")
    return directory


def test_containers_have_names_and_limits(tmp_path):
    add(tmp_path, NUMBER, limit="4000")
    add(tmp_path, "ffffffffffff")
    web, foreign = {"container": "web"}, {"container": "ffffffffffff"}
    assert system.containers(tmp_path) == {
        "parkraum_container_memory_bytes": [(web, 700), (foreign, 700)],
        "parkraum_container_memory_limit_bytes": [(web, 4000)],
        "parkraum_container_cpu_seconds_total": [(web, 2.5), (foreign, 2.5)],
    }


def test_own_container_has_a_name_too(monkeypatch):
    monkeypatch.setattr(system.socket, "gethostname", lambda: "eeeeeeeeeeee")
    assert system.container_name("eeeeeeeeeeee") == "monitor"


def test_container_ending_meanwhile_is_skipped(tmp_path):
    (add(tmp_path, NUMBER) / "memory.stat").unlink()
    assert all(samples == [] for samples in system.containers(tmp_path).values())


@pytest.mark.parametrize(
    ("host", "name"),
    [
        ("parkraum-web-1.parkraum_default", "web"),
        ("parkraum-web-2.parkraum_default", "web-2"),
        ("parkraum-pipeline-run-1ab.parkraum_default", "pipeline-run-1ab"),
    ],
)
def test_names_are_unique_and_short(host, name):
    assert system.short_name(host) == name


def test_only_real_network_cards_count(tmp_path):
    for name in ("eth0", "veth1"):
        folder = tmp_path / "class/net" / name / "statistics"
        folder.mkdir(parents=True)
        (folder / "rx_bytes").write_text("5\n")
        (folder / "tx_bytes").write_text("6\n")
    (tmp_path / "class/net/eth0/device").mkdir()
    assert system.network(tmp_path) == {
        "parkraum_network_bytes_total": [
            ({"device": "eth0", "direction": "rx"}, 5),
            ({"device": "eth0", "direction": "tx"}, 6),
        ]
    }


def test_values_are_missing_outside_the_container(tmp_path):
    assert all(samples == [] for samples in system.containers(tmp_path).values())
    assert system.network(tmp_path) == {"parkraum_network_bytes_total": []}


def test_counters_are_marked_as_such():
    assert "# TYPE parkraum_x_total counter" in metrics.render("parkraum_x_total", "x", [])
