"""Unit tests for the Moon's next transit (culmination) — no network access required."""

import asyncio
import unittest
from datetime import UTC, datetime, timedelta
from math import degrees

import ephem

from pyastroweatherio.dataclasses import GeoLocationData
from pyastroweatherio.helper_functions import AstronomicalRoutines

LOCATIONS = {
    "munich": (48.14, 11.58, 520),
    "sydney": (-33.87, 151.21, 50),
    "tromso": (69.65, 18.96, 10),
    "quito": (-0.18, -78.47, 2850),
}


def routines(location, forecast_time):
    lat, lon, elevation = LOCATIONS[location]
    geo = GeoLocationData(data={"latitude": lat, "longitude": lon, "elevation": elevation, "timezone_info": "UTC"})
    return AstronomicalRoutines(geo, forecast_time=forecast_time)


def sampled_next_maximum(location, start, step=timedelta(seconds=30), span=timedelta(hours=26)):
    """Find the Moon's next altitude maximum by sampling, independent of ephem's transit search."""
    lat, lon, elevation = LOCATIONS[location]
    observer = ephem.Observer()
    observer.lat, observer.lon, observer.elevation, observer.pressure = str(lat), str(lon), elevation, 0
    moon = ephem.Moon()

    def altitude(t):
        observer.date = t
        moon.compute(observer)
        return degrees(float(moon.alt))

    times = [start + i * step for i in range(int(span / step))]
    alts = [altitude(t) for t in times]
    for i in range(1, len(alts) - 1):
        if alts[i - 1] < alts[i] >= alts[i + 1]:
            return times[i], alts[i]
    raise AssertionError("no maximum found")


def moon_azimuth(location, when):
    lat, lon, elevation = LOCATIONS[location]
    observer = ephem.Observer()
    observer.lat, observer.lon, observer.elevation, observer.pressure = str(lat), str(lon), elevation, 0
    observer.date = when
    return degrees(float(ephem.Moon(observer).az))


class TestMoonTransit(unittest.TestCase):
    def test_matches_sampled_maximum(self):
        # The transit is the meridian crossing. Because the Moon's declination changes
        # quickly, its altitude maximum can be a few minutes off (up to ~10 min at high
        # latitudes), but the altitude differs by only a few hundredths of a degree.
        starts = [
            datetime(2026, 11, 30, 12, 0, tzinfo=UTC),
            datetime(2026, 6, 15, 3, 30, tzinfo=UTC),
            datetime(2027, 2, 1, 21, 45, tzinfo=UTC),
        ]
        for location in LOCATIONS:
            for start in starts:
                with self.subTest(location=location, start=start):
                    transit, altitude = routines(location, start)._moon_next_transit()
                    expected_time, expected_alt = sampled_next_maximum(location, start)
                    self.assertLessEqual(abs(transit - expected_time), timedelta(minutes=15))
                    self.assertAlmostEqual(altitude, expected_alt, delta=0.05)
                    # On the meridian the Moon is due south (az 180) or due north (az 0)
                    azimuth = moon_azimuth(location, transit)
                    self.assertLess(min(abs(azimuth - 180), azimuth, 360 - azimuth), 0.01)

    def test_is_next_transit_after_forecast_time(self):
        start = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
        transit, _ = routines("munich", start)._moon_next_transit()
        self.assertGreater(transit, start)
        # The Moon transits about every 24h 50min
        self.assertLess(transit - start, timedelta(hours=25))
        self.assertEqual(transit.tzinfo, UTC)

    def test_transit_below_horizon_is_negative(self):
        # Full Moon around midsummer north of the Arctic Circle never rises
        start = datetime(2025, 6, 11, 0, 0, tzinfo=UTC)
        _, altitude = routines("tromso", start)._moon_next_transit()
        self.assertLess(altitude, 0)

    def test_moon_data_contains_transit(self):
        start = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
        r = routines("munich", start)
        r._calculate_sun()
        r._calculate_moon()
        moon = asyncio.run(r.moon_data())
        self.assertIsNotNone(moon)
        self.assertIsInstance(moon.next_transit, datetime)
        self.assertIsInstance(moon.transit_altitude, float)
        self.assertGreater(moon.next_transit, start)


if __name__ == "__main__":
    unittest.main()
