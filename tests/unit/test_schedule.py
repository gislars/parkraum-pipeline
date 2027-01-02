"""Uhrzeiten von `parkraum follow`."""

from datetime import UTC, datetime, time, timedelta

import pytest

from parkraum import schedule
from parkraum.errors import ParkraumError

TIMES = schedule.parse("01:30, 00:30,01:00")


def at(day, hour, minute=0):
    return datetime(2026, 1, day, hour, minute, tzinfo=UTC)


def test_times_are_sorted():
    assert [time(0, 30), time(1), time(1, 30)] == TIMES


@pytest.mark.parametrize("text", ["", "24:00", "0:30;1:00", "86400", "1:00,1:29", "0:10,23:50"])
def test_wrong_times_are_named(text):
    with pytest.raises(ParkraumError, match="FOLLOW_AT"):
        schedule.parse(text)


@pytest.mark.parametrize(
    ("moment", "done", "expected"),
    [
        (at(1, 20), False, at(2, 0, 30)),
        (at(2, 0, 30), False, at(2, 1)),
        (at(2, 0, 30), True, at(3, 0, 30)),
        (at(2, 1, 30), False, at(3, 0, 30)),
    ],
)
def test_next_time(moment, done, expected):
    assert schedule.following(TIMES, moment, done=done) == expected


@pytest.mark.parametrize(
    ("data", "expected"),
    [(None, False), (at(1, 1, 34), False), (at(1, 21, 21), True)],
)
def test_late_data_of_the_day_before_is_not_current(data, expected):
    assert schedule.is_current(TIMES, data, at(2, 0, 30)) is expected


def test_missed_times_are_skipped():
    assert schedule.latest(TIMES, at(2, 0, 30), at(2, 0, 25)) == at(2, 0, 30)
    assert schedule.latest(TIMES, at(2, 0, 30), at(2, 1, 10)) == at(2, 1)
    assert schedule.latest(TIMES, at(2, 0, 30), at(7, 0, 40)) == at(7, 0, 30)


def test_requests_are_spread_around_the_time():
    slot = at(2, 0, 30)
    starts = {schedule.spread(slot) for _ in range(200)}
    assert len(starts) > 100
    assert at(2, 0, 25) <= min(starts) < slot < max(starts) <= at(2, 0, 35)
    assert timedelta(minutes=5) == schedule.SPREAD
