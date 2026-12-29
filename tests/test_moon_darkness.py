"""Offline tests for whole-night Moon flags (all times UTC)."""

import asyncio
from datetime import UTC, datetime

import pytest

from pyastroweatherio.dataclasses import GeoLocationData
from pyastroweatherio.helper_functions import AstronomicalRoutines


def adelaide(day, hour, minute=0):
    geo = GeoLocationData(
        data={"latitude": -34.93, "longitude": 138.60, "elevation": 50, "timezone_info": "Australia/Adelaide"}
    )
    now = datetime(2026, 12, day, hour, minute, tzinfo=UTC)
    r = AstronomicalRoutines(geo, forecast_time=now)
    asyncio.run(r.need_update())
    return r, asyncio.run(r.darkness_data())


@pytest.mark.parametrize("hour,minute", [(3, 40), (12, 0), (16, 0)])
def test_moon_sets_during_night(hour, minute):
    # Issue #7: already up at dusk (~11:44), sets at ~15:13, dawn at ~17:40.
    r, data = adelaide(18, hour, minute)
    assert data.deep_sky_darkness_moon_sets
    assert not data.deep_sky_darkness_moon_always_down
    assert not data.deep_sky_darkness_moon_always_up
    # Only the time after moonset counts, or the remaining time if it has set.
    _, dawn = r.night_interval()
    moonset = datetime(2026, 12, 18, 15, 13, tzinfo=UTC)
    expected = (dawn - max(moonset, r._forecast_time)).total_seconds()
    assert data.deep_sky_darkness == pytest.approx(expected, abs=60)


@pytest.mark.parametrize("hour", [10, 11, 13])
def test_moon_up_all_night(hour):
    # Moonrise at ~10:33, before dusk. The result must not flip at moonrise.
    _, data = adelaide(24, hour)
    assert data.deep_sky_darkness_moon_always_up
    assert not data.deep_sky_darkness_moon_always_down
    assert data.deep_sky_darkness == 0


@pytest.mark.parametrize("hour", [10, 11, 13])
def test_moon_down_all_night(hour):
    # Moonset at ~10:20, before dusk.
    r, data = adelaide(9, hour)
    assert data.deep_sky_darkness_moon_always_down
    assert not data.deep_sky_darkness_moon_always_up
    dusk, dawn = r.night_interval()
    assert data.deep_sky_darkness == (dawn - max(dusk, r._forecast_time)).total_seconds()


@pytest.mark.parametrize("hour", [12, 17])
def test_moon_rises_during_night(hour):
    # Moonrise at ~16:08. Even after it rises, neither whole-night flag applies.
    _, data = adelaide(3, hour)
    assert not data.deep_sky_darkness_moon_always_down
    assert not data.deep_sky_darkness_moon_always_up


def test_moon_below_horizon_for_several_days():
    geo = GeoLocationData(data={"latitude": 69.65, "longitude": 18.96, "elevation": 50, "timezone_info": "Europe/Oslo"})
    r = AstronomicalRoutines(geo, forecast_time=datetime(2026, 11, 12, 11, tzinfo=UTC))
    asyncio.run(r.need_update())
    data = asyncio.run(r.darkness_data())
    assert data.deep_sky_darkness_moon_always_down
    assert not data.deep_sky_darkness_moon_always_up
