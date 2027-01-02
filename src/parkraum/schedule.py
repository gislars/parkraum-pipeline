"""Uhrzeiten, zu denen `parkraum follow` nach OSM-Änderungen fragt (ADR 0024)."""

import random
from datetime import UTC, date, datetime, time, timedelta

from parkraum.errors import ParkraumError

# Gefragt wird bis zu so viel früher oder später, damit nicht alle zur selben Sekunde anfragen.
SPREAD = timedelta(minutes=5)
# Neue Dateien gibt es nur einmal am Tag, dichtere Abfragen belasten nur den Server.
MIN_GAP = timedelta(minutes=30)


def parse(text: str) -> list[time]:
    """Liest Uhrzeiten wie „00:30,01:00“, gemeint ist UTC."""
    try:
        times = {datetime.strptime(part.strip(), "%H:%M").time() for part in text.split(",")}
    except ValueError:
        raise ParkraumError(
            f"FOLLOW_AT: {text} ist ungültig. Erwartet werden Uhrzeiten in UTC, z. B. 00:30,01:00"
        ) from None
    found = sorted(times)
    starts = [_on(date.min, at) for at in found]
    gaps = zip(starts, [*starts[1:], starts[0] + timedelta(days=1)], strict=True)
    if any(later - earlier < MIN_GAP for earlier, later in gaps):
        raise ParkraumError(
            f"FOLLOW_AT: Zwischen den Uhrzeiten in {text} fehlen 30 Minuten Abstand."
        )
    return found


def following(times: list[time], moment: datetime, *, done: bool = False) -> datetime:
    """Nächster Termin nach dem Zeitpunkt. Ist der Tag erledigt, erst am folgenden Tag."""
    today = moment.date()
    if not done:
        for at in times:
            if _on(today, at) > moment:
                return _on(today, at)
    return _on(today + timedelta(days=1), times[0])


def latest(times: list[time], slot: datetime, now: datetime) -> datetime:
    """Der jüngste erreichte Termin. Versäumte werden nicht einzeln nachgeholt."""
    while (later := following(times, slot)) <= now:
        slot = later
    return slot


def spread(slot: datetime) -> datetime:
    """Zufälliger Zeitpunkt rund um den Termin."""
    return slot + random.uniform(-1, 1) * SPREAD  # noqa: S311 - kein Geheimnis


def is_current(times: list[time], data: datetime | None, slot: datetime) -> bool:
    """Ob der Datenstand schon die Datei dieses Tages enthält, nicht nur eine verspätete vom Vortag.

    Ältere Dateien reichen höchstens bis zur letzten Abfrage des Vortags.
    """
    return data is not None and data > _on(slot.date() - timedelta(days=1), times[-1]) + SPREAD


def _on(day: date, at: time) -> datetime:
    return datetime.combine(day, at, UTC)
