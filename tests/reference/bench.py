"""Misst die Rechenzeit je Stufe an Nord-Neukölln und vergleicht mit Richtwerten."""

import json
import sys
from pathlib import Path
from time import perf_counter

from parkraum.database import connect
from tests.reference import neukoelln

RUNS = 7
BUDGET = Path(__file__).with_suffix(".json")
# Erst eine deutliche Verschlechterung zählt, Schwankungen nicht.
FACTOR = 1.5
TOLERANCE_SECONDS = 0.1
# Feste Rechnung ohne Bezug zur Pipeline: zeigt, wie schnell der Rechner gerade ist.
YARDSTICK = """
    select st_area(st_union(st_buffer(st_makepoint(i % 60, i / 60), 0.7, 16)))
    from generate_series(1, 3600) as i
"""


def measure() -> dict[str, float]:
    """Kürzeste Zeit je Stufe aus mehreren Läufen, der erste zum Aufwärmen."""
    with connect() as conn:
        neukoelln.load(conn)
        neukoelln.calculate(conn)
        runs = []
        for _ in range(RUNS):
            started = perf_counter()
            conn.execute(YARDSTICK).fetchall()
            yardstick = perf_counter() - started
            stages = neukoelln.calculate(conn).stages
            runs.append({"Vergleich": yardstick, **stages, "gesamt": sum(stages.values())})
    return {name: round(min(run[name] for run in runs), 3) for name in runs[0]}


def main() -> None:
    """Vergleicht, oder schreibt mit einem Dateinamen als Argument neue Richtwerte."""
    if not neukoelln.SOURCE.exists():
        sys.exit(f"{neukoelln.SOURCE} fehlt, siehe README")
    found = measure()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
        return
    budget = json.loads(BUDGET.read_text(encoding="utf-8"))
    speed = found.pop("Vergleich") / budget.pop("Vergleich")
    print(f"Der Rechner braucht gerade das {speed:.2f}-Fache der Zeit vom Richtwert.")
    slow = []
    print(f"{'Stufe':<16}{'Richtwert':>10}{'gemessen':>10}")
    for name, seconds in found.items():
        expected = budget.get(name, 0) * speed
        is_slow = seconds > expected * FACTOR + TOLERANCE_SECONDS
        if is_slow:
            slow.append(name)
        mark = "  zu langsam" if is_slow else ""
        print(f"{name:<16}{expected:>8.2f} s{seconds:>8.2f} s{mark}")
    if slow:
        sys.exit(
            "Deutlich langsamer als der Richtwert: "
            + ", ".join(slow)
            + "\nGewollt? Dann `make bench ARGS=tests/reference/bench.json` ausführen."
        )


if __name__ == "__main__":
    main()
