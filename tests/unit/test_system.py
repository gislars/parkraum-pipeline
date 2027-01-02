"""Verbrauch von Containern und Netzwerk aus einem nachgebauten /sys."""

import os
import socket
import stat
import subprocess
import time
from pathlib import Path

import pytest

from parkraum import system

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
    directory = add(tmp_path, NUMBER, limit="4000")
    add(tmp_path, "ffffffffffff")
    web, foreign = {"container": "web"}, {"container": "ffffffffffff"}
    assert system.containers(tmp_path) == {
        "parkraum_container_memory_bytes": [(web, 700), (foreign, 700)],
        "parkraum_container_memory_limit_bytes": [(web, 4000)],
        "parkraum_container_cpu_seconds_total": [(web, 2.5), (foreign, 2.5)],
    }
    # Endet ein Container mitten im Lesen, fehlt nur er.
    (directory / "memory.stat").unlink()
    assert system.containers(tmp_path)["parkraum_container_memory_bytes"] == [(foreign, 700)]


def test_only_real_network_cards_count(tmp_path):
    for name in ("eth0", "veth1"):
        folder = tmp_path / "class/net" / name / "statistics"
        folder.mkdir(parents=True)
        (folder / "rx_bytes").write_text("5\n")
        (folder / "tx_bytes").write_text("6\n")
        for number, kind in enumerate(("rx_errors", "rx_dropped", "tx_errors", "tx_dropped")):
            (folder / kind).write_text(f"{number}\n")
    (tmp_path / "class/net/eth0/device").mkdir()
    assert system.network(tmp_path) == {
        "parkraum_network_bytes_total": [
            ({"device": "eth0", "direction": "rx"}, 5),
            ({"device": "eth0", "direction": "tx"}, 6),
        ],
        "parkraum_network_problems_total": [
            ({"device": "eth0", "direction": "rx", "kind": "errors"}, 0),
            ({"device": "eth0", "direction": "rx", "kind": "dropped"}, 1),
            ({"device": "eth0", "direction": "tx", "kind": "errors"}, 2),
            ({"device": "eth0", "direction": "tx", "kind": "dropped"}, 3),
        ],
    }


def test_downloads_report_when_they_were_written(tmp_path):
    listing = tmp_path / "exports.json"
    assert system.downloads(listing) == {"parkraum_downloads_timestamp_seconds": []}
    listing.write_text("[]")
    os.utime(listing, (1000, 1000))
    assert system.downloads(listing) == {"parkraum_downloads_timestamp_seconds": [({}, 1000)]}


def write_status(tmp_path, pending):
    """Führt monitoring/server.sh mit einem nachgebauten apt-get aus."""
    script = Path(__file__).parents[2] / "monitoring/server.sh"
    for folder in ("bin", "monitoring", "output"):
        (tmp_path / folder).mkdir()
    copy = tmp_path / "monitoring/server.sh"
    copy.write_text(script.read_text())
    apt = tmp_path / "bin/apt-get"
    apt.write_text(f"#!/bin/sh\ncat <<'END'\n{pending}\nEND\n")
    apt.chmod(apt.stat().st_mode | stat.S_IXUSR)
    path = f"{tmp_path / 'bin'}:{os.environ['PATH']}"
    subprocess.run(["sh", copy], check=True, env={"PATH": path})
    return tmp_path / "output/server.txt"


def test_pending_updates_come_from_the_script(tmp_path):
    pending = (
        "Inst libc6 [2.1] (2.2 Ubuntu:26.04/resolute-updates, Ubuntu:26.04/resolute-security)\n"
        "Inst docker-ce [5:29.1] (5:29.2 Docker CE:resolute [amd64])\n"
        "Conf libc6 (2.2 Ubuntu:26.04/resolute-security [amd64])"
    )
    found = system.updates(write_status(tmp_path, pending))
    assert found["parkraum_server_updates"] == [({"kind": "updates"}, 2), ({"kind": "security"}, 1)]
    assert found["parkraum_server_reboot_required"] == [
        ({}, float(Path("/run/reboot-required").exists()))
    ]


def test_bans_come_from_the_script(tmp_path):
    """Führt proxy/fail2ban/bans.sh mit nachgebautem fail2ban-client und ohne root aus."""
    commands = {
        "fail2ban-client": """if [ $# = 1 ]; then printf '`- Jail list:\\tsshd, parkraum-scan\\n'
elif [ "$2" = sshd ]; then printf '   |- Currently banned:\\t0\\n   |- Total banned:\\t7\\n'
else printf '   |- Currently banned:\\t3\\n   `- Banned IP list:\\t192.0.2.1\\n'; fi""",
        "runuser": 'shift 3; exec "$@"',
    }
    for name, text in commands.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{text}\n")
        (tmp_path / name).chmod(0o755)
    script = Path(__file__).parents[2] / "proxy/fail2ban/bans.sh"
    target = tmp_path / "bans.txt"
    path = f"{tmp_path}:{os.environ['PATH']}"
    subprocess.run(["sh", script, target], check=True, env={"PATH": path})
    assert "192.0.2.1" not in target.read_text()
    assert system.bans(target) == {
        "parkraum_banned_addresses": [({"jail": "sshd"}, 0), ({"jail": "parkraum-scan"}, 3)]
    }


def test_values_are_missing_when_unknown_or_old(tmp_path):
    """Ein alter Stand darf nicht wie ein aktueller aussehen."""
    status = tmp_path / "status.txt"
    cases = [
        (system.updates, "updates 1\nsecurity 0\nreboot 1\n", 25 * 3600),
        (system.bans, "sshd 1\n", 6 * 60),
    ]
    for read, valid, too_old in cases:
        status.unlink(missing_ok=True)
        missing = read(status)
        assert all(samples == [] for samples in missing.values())
        status.write_text("kaputt\n")
        assert read(status) == missing
        status.write_text(valid)
        assert read(status) != missing
        old = time.time() - too_old
        os.utime(status, (old, old))
        assert read(status) == missing
