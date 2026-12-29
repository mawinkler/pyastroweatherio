"""Offline tests for the imaging window and the dew risk."""

from datetime import UTC, datetime, timedelta

from pyastroweatherio.dataclasses import GeoLocationData
from pyastroweatherio.helper_functions import AstronomicalRoutines
from pyastroweatherio.night_planning import (
    HourlySample,
    ImagingWindow,
    find_dew_risk_from,
    find_imaging_window,
    keep_window_start,
)

DAY = datetime(2026, 12, 1, tzinfo=UTC)
NIGHT_START = DAY.replace(hour=17, minute=15)
NIGHT_END = DAY.replace(hour=4, minute=50) + timedelta(days=1)
AFTERNOON = DAY.replace(hour=14)


def at(hour, day_offset=0):
    return DAY + timedelta(days=day_offset, hours=hour)


def samples(start_hour, conditions, spreads=None):
    """Hourly samples from start_hour on, wrapping past midnight."""
    spreads = spreads or [5.0] * len(conditions)
    return [
        HourlySample(time=at(start_hour) + timedelta(hours=i), condition=c, dew_spread=s)
        for i, (c, s) in enumerate(zip(conditions, spreads))
    ]


def window(data, now=AFTERNOON, threshold=60):
    return find_imaging_window(data, NIGHT_START, NIGHT_END, threshold, now)


def test_longest_run_wins():
    # 14:00 ... 05:00: good 14-20 (from dusk 17:15 on 3.75 h), bad 21, good 22-02 (5 h)
    data = samples(14, [90, 90, 90, 90, 70, 70, 70, 10, 80, 80, 80, 80, 80, 20, 20, 20])
    w = window(data)
    assert (w.start, w.end) == (at(22), at(3, 1))
    assert w.condition == 80
    assert w.duration == timedelta(hours=5)


def test_daylight_hours_do_not_count():
    # Good the whole afternoon and evening, but only from dusk on it counts
    data = samples(14, [90] * 6 + [10] * 10)
    w = window(data)
    assert (w.start, w.end) == (NIGHT_START, at(20))


def test_window_ends_at_dawn():
    data = samples(14, [10] * 12 + [90] * 6)  # good from 02:00 until 07:00
    w = window(data)
    assert (w.start, w.end) == (at(2, 1), NIGHT_END)


def test_equal_runs_earlier_wins():
    data = samples(18, [80, 80, 10, 80, 80, 10])
    w = window(data)
    assert w.start == at(18)


def test_threshold_is_inclusive():
    assert window(samples(18, [60, 60])) is not None
    assert window(samples(18, [59, 59])) is None


def test_no_window():
    assert window(samples(14, [10] * 16)) is None


def test_running_window_starts_now():
    # The forecast starts at the current hour, the window started earlier
    now = at(23) + timedelta(minutes=20)
    data = samples(23, [80, 80, 80, 10, 10, 10])
    w = window(data, now=now)
    assert (w.start, w.end) == (now, at(2, 1))


def test_gap_in_samples_splits_the_run():
    data = samples(18, [80, 80]) + samples(21, [80])  # no sample for 20:00
    w = window(data)
    assert (w.start, w.end) == (at(18), at(20))


def test_keep_window_start_while_running():
    previous = ImagingWindow(start=at(22), end=at(3, 1), condition=80)
    now = at(23) + timedelta(minutes=20)
    current = ImagingWindow(start=now, end=at(2, 1), condition=75)
    kept = keep_window_start(previous, current, now)
    assert (kept.start, kept.end, kept.condition) == (at(22), at(2, 1), 75)


def test_keep_window_start_not_before_it_runs():
    previous = ImagingWindow(start=at(22), end=at(3, 1), condition=80)
    current = ImagingWindow(start=at(23), end=at(3, 1), condition=80)
    # The forecast changed before the window started: take the new one
    assert keep_window_start(previous, current, at(20)) is current


def test_keep_window_start_not_for_a_later_window():
    previous = ImagingWindow(start=at(22), end=at(23), condition=80)
    now = at(23) + timedelta(minutes=10)
    current = ImagingWindow(start=at(1, 1), end=at(3, 1), condition=80)
    assert keep_window_start(previous, current, now) is current


def test_dew_risk_from_first_hour_below_threshold():
    data = samples(14, [0] * 12, spreads=[1.0, 1.0, 6, 5, 4, 3.5, 2.9, 2.0, 1.0, 1.0, 1.0, 1.0])
    # 14:00 and 15:00 are below the threshold, but before dusk
    assert find_dew_risk_from(data, NIGHT_START, NIGHT_END, 3.0, AFTERNOON) == at(20)


def test_dew_risk_already_now():
    now = at(21) + timedelta(minutes=30)
    data = samples(21, [0] * 3, spreads=[1.0, 1.0, 1.0])
    assert find_dew_risk_from(data, NIGHT_START, NIGHT_END, 3.0, now) == now


def test_no_dew_risk():
    assert find_dew_risk_from(samples(14, [0] * 16), NIGHT_START, NIGHT_END, 3.0, AFTERNOON) is None


def routines(lat, lon, forecast_time):
    geo = GeoLocationData(data={"latitude": lat, "longitude": lon, "elevation": 0, "timezone_info": "UTC"})
    r = AstronomicalRoutines(geo, forecast_time=forecast_time)
    r._calculate_sun()
    return r


def test_night_interval_during_the_day():
    r = routines(48.14, 11.58, datetime(2026, 12, 1, 12, 0))
    start, end = r.night_interval()
    assert start.date() == end.date() - timedelta(days=1) == datetime(2026, 12, 1).date()
    assert start < end


def test_night_interval_during_the_night():
    now = datetime(2026, 12, 1, 23, 0)
    r = routines(48.14, 11.58, now)
    start, end = r.night_interval()
    assert start < now.replace(tzinfo=UTC) < end


def test_no_night_interval_in_polar_summer():
    # No astronomical darkness in Tromsø in June
    r = routines(69.65, 18.96, datetime(2026, 6, 15, 12, 0))
    interval = r.night_interval()
    if interval is not None:
        start, end = interval
        assert start > datetime(2026, 6, 15, tzinfo=UTC) + timedelta(days=30)
