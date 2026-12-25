"""Verbrauch der Container und des Netzwerks, direkt aus /sys des Servers (ADR 0029).

So braucht es keinen weiteren Dienst und keinen Zugriff auf Docker, der so viel darf wie root.
"""

import re
import socket
from contextlib import suppress
from functools import lru_cache
from pathlib import Path

SYS = Path("/host/sys")  # so eingehängt in compose.yaml
OWN_NAME = "monitor"
SHORT_ID = 12  # unter der gekürzten Nummer kennt das Docker-Netz jeden Container

Sample = tuple[dict[str, str], float]


def containers(sys: Path = SYS) -> dict[str, list[Sample]]:
    """Speicher und Prozessorzeit je Container."""
    found: dict[str, dict[str, float]] = {
        "parkraum_container_memory_bytes": {},
        "parkraum_container_memory_limit_bytes": {},
        "parkraum_container_cpu_seconds_total": {},
    }
    memory, limit, cpu = found.values()
    for directory in sorted((sys / "fs/cgroup/system.slice").glob("docker-*.scope")):
        # Ein Container kann mitten im Lesen enden.
        with suppress(OSError):
            name = container_name(directory.name.removeprefix("docker-")[:SHORT_ID])
            unused = _table(directory / "memory.stat")["inactive_file"]
            used = float((directory / "memory.current").read_text())
            maximum = (directory / "memory.max").read_text().strip()
            cpu[name] = _table(directory / "cpu.stat")["usage_usec"] / 1e6
            # Wie `docker stats`: ohne Dateien im Speicher, die jederzeit weichen können.
            memory[name] = max(used - unused, 0)
            if maximum != "max":
                limit[name] = float(maximum)
    return {
        metric: [({"container": name}, value) for name, value in values.items()]
        for metric, values in found.items()
    }


def network(sys: Path = SYS) -> dict[str, list[Sample]]:
    """Übertragene Daten je Netzwerkkarte, ohne die Netze zwischen den Containern."""
    samples: list[Sample] = []
    for device in sorted((sys / "class/net").glob("*")):
        if not (device / "device").exists():
            continue
        with suppress(OSError):
            for direction in ("rx", "tx"):
                value = float((device / f"statistics/{direction}_bytes").read_text())
                samples.append(({"device": device.name, "direction": direction}, value))
    return {"parkraum_network_bytes_total": samples}


@lru_cache(maxsize=1000)
def container_name(number: str) -> str:
    """Name wie in compose.yaml. Container aus fremden Netzen behalten ihre Nummer."""
    # Sich selbst findet ein Container in seiner Hosts-Datei, und dort steht nur die Nummer.
    if number == socket.gethostname():
        return OWN_NAME
    try:
        host = socket.gethostbyaddr(socket.gethostbyname(number))[0]
    except OSError:
        return number
    return short_name(host)


def short_name(host: str) -> str:
    """Aus `projekt-web-1.projekt_default` wird `web`."""
    name, _, net = host.partition(".")
    return re.sub(r"-1$", "", name.removeprefix(f"{net.removesuffix('_default')}-"))


def _table(path: Path) -> dict[str, float]:
    lines = (line.split() for line in path.read_text().splitlines())
    return {key: float(value) for key, value in lines}
