"""Offline tests for the actual sunrise and sunset (all times UTC)."""

import asyncio
from datetime import UTC, datetime

import pytest

from pyastroweatherio.dataclasses import GeoLocationData
from pyastroweatherio.helper_functions import AstronomicalRoutines


def berlin(month, day, hour):
    geo = GeoLocationData(
        data={"latitude": 52.52, "longitude": 13.405, "elevation": 34, "timezone_info": "Europe/Berlin"}
    )
    r = AstronomicalRoutines(geo, forecast_time=datetime(2026, month, day, hour, tzinfo=UTC))
    asyncio.run(r.need_update())
    return asyncio.run(r.sun_data())


def near(actual, expected, minutes=2):
    return abs((actual - expected).total_seconds()) <= minutes * 60


@pytest.mark.parametrize(
    "month,day,sunset,sunrise",
    [
        # USNO: 2026-06-21 sunset 19:33, 2026-06-22 sunrise 02:43.
        (6, 21, datetime(2026, 6, 21, 19, 33, tzinfo=UTC), datetime(2026, 6, 22, 2, 43, tzinfo=UTC)),
        # USNO: 2026-12-21 sunset 14:54, 2026-12-22 sunrise 07:16.
        (12, 21, datetime(2026, 12, 21, 14, 54, tzinfo=UTC), datetime(2026, 12, 22, 7, 16, tzinfo=UTC)),
    ],
)
def test_actual_sunrise_sunset(month, day, sunset, sunrise):
    sun = berlin(month, day, 12)
    assert near(sun.next_setting_visual, sunset)
    assert near(sun.next_rising_visual, sunrise)


def test_civil_twilight_unchanged():
    # sun_next_rising/setting keep returning civil twilight, which lies
    # outside the actual sunrise/sunset. USNO: civil twilight ends 15:36.
    sun = berlin(12, 21, 12)
    assert sun.next_setting_civil > sun.next_setting_visual
    assert sun.next_rising_civil < sun.next_rising_visual
    assert near(sun.next_setting_civil, datetime(2026, 12, 21, 15, 36, tzinfo=UTC))
