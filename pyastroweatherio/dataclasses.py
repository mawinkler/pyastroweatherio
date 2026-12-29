"""Defines the Data Classes used."""

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TypedDict

from typeguard import typechecked

from pyastroweatherio.night_planning import ImagingWindow

from pyastroweatherio.const import (
    CONDITION,
    CONDITION_PLAIN,
    DEEP_SKY_THRESHOLD,
    DEW_SPREAD_THRESHOLD,
    LIFTED_INDEX_PLAIN,
    LIFTED_INDEX_RANGE,
    LIFTED_INDEX_VALUE,
    MAG_DEGRATION_MAX,
    SEEING_MAX,
    WIND10M_DIRECTON,
    WIND10M_MAX,
    WIND10M_PLAIN,
    WIND10M_RANGE,
    WIND10M_VALUE,
)


@dataclass
class TimeDataModel(TypedDict):
    """Model for time data"""

    forecast_time: datetime


@typechecked
class TimeData:
    """A representation of the time data of forecasts."""

    def __init__(self, *, data: TimeDataModel):
        self.forecast_time = data["forecast_time"]


class GeoLocationDataModel(TypedDict):
    """Model for the location"""

    latitude: float
    longitude: float
    elevation: float
    timezone_info: str


@typechecked
class GeoLocationData:
    """A representation of the geographic location."""

    def __init__(self, *, data: GeoLocationDataModel):
        self.latitude = data["latitude"]
        self.longitude = data["longitude"]
        self.elevation = data["elevation"]
        self.timezone_info = data["timezone_info"]


class SunDataModel(TypedDict):
    """Model for Sun data"""

    altitude: float
    azimuth: float
    next_rising_astro: datetime
    next_rising_civil: datetime
    next_rising_nautical: datetime
    next_rising_visual: datetime
    next_setting_astro: datetime
    next_setting_civil: datetime
    next_setting_nautical: datetime
    next_setting_visual: datetime
    previous_rising_astro: datetime
    previous_setting_astro: datetime
    constellation: str


@typechecked
class SunData:
    """A representation of Sun data class."""

    def __init__(self, *, data: SunDataModel):
        self.altitude = data["altitude"]
        self.azimuth = data["azimuth"]
        self.next_rising_astro = data["next_rising_astro"]
        self.next_rising_civil = data["next_rising_civil"]
        self.next_rising_nautical = data["next_rising_nautical"]
        self.next_rising_visual = data["next_rising_visual"]
        self.next_setting_astro = data["next_setting_astro"]
        self.next_setting_civil = data["next_setting_civil"]
        self.next_setting_nautical = data["next_setting_nautical"]
        self.next_setting_visual = data["next_setting_visual"]
        self.previous_rising_astro = data["previous_rising_astro"]
        self.previous_setting_astro = data["previous_setting_astro"]
        self.constellation = data["constellation"]


class MoonDataModel(TypedDict):
    """Model for Moon data"""

    altitude: float
    angular_size: float
    avg_angular_size: float
    avg_distance_km: float
    azimuth: float
    distance: float
    distance_km: float
    next_full_moon: datetime
    next_new_moon: datetime
    previous_new_moon: datetime
    next_rising: datetime
    next_setting: datetime
    next_transit: datetime | None
    transit_altitude: float | None
    phase: float
    icon: str
    previous_rising: datetime
    previous_setting: datetime
    relative_distance: float
    relative_size: float
    constellation: str
    next_dark_night: datetime | None


@typechecked
class MoonData:
    """A representation of Moon data class."""

    def __init__(self, *, data: MoonDataModel):
        self.altitude = data["altitude"]
        self.angular_size = data["angular_size"]
        self.avg_angular_size = data["avg_angular_size"]
        self.avg_distance_km = data["avg_distance_km"]
        self.azimuth = data["azimuth"]
        self.distance = data["distance"]
        self.distance_km = data["distance_km"]
        self.next_full_moon = data["next_full_moon"]
        self.next_new_moon = data["next_new_moon"]
        self.previous_new_moon = data["previous_new_moon"]
        self.next_rising = data["next_rising"]
        self.next_setting = data["next_setting"]
        self.next_transit = data["next_transit"]
        self.transit_altitude = data["transit_altitude"]
        self.phase = data["phase"]
        self.icon = data["icon"]
        self.previous_rising = data["previous_rising"]
        self.previous_setting = data["previous_setting"]
        self.relative_distance = data["relative_distance"]
        self.relative_size = data["relative_size"]
        self.constellation = data["constellation"]
        self.next_dark_night = data["next_dark_night"]


class DarknessDataModel(TypedDict):
    """Model for deep sky darkness"""

    deep_sky_darkness_moon_rises: bool
    deep_sky_darkness_moon_sets: bool
    deep_sky_darkness_moon_always_up: bool
    deep_sky_darkness_moon_always_down: bool
    deep_sky_darkness: float


@typechecked
class DarknessData:
    """A representation of darkness data class."""

    def __init__(self, *, data: DarknessDataModel):
        self.deep_sky_darkness_moon_rises = data["deep_sky_darkness_moon_rises"]
        self.deep_sky_darkness_moon_sets = data["deep_sky_darkness_moon_sets"]
        self.deep_sky_darkness_moon_always_up = data["deep_sky_darkness_moon_always_up"]
        self.deep_sky_darkness_moon_always_down = data["deep_sky_darkness_moon_always_down"]
        self.deep_sky_darkness = data["deep_sky_darkness"]


class ConditionDataModel(TypedDict):
    """Model for weather conditions"""

    cloudcover: float
    cloud_area_fraction: float
    cloud_area_fraction_high: float
    cloud_area_fraction_low: float
    cloud_area_fraction_medium: float
    fog_area_fraction: float
    fog2m: float
    seeing: float
    transparency: float
    lifted_index: float
    condition_percentage: int
    rh2m: float
    wind_speed: float
    wind_from_direction: float
    temp2m: float
    dewpoint2m: float
    weather: str
    weather6: str
    precipitation_amount: float
    precipitation_amount6: float
    moon_altitude: float
    moon_illuminance: float
    aerosol_optical_depth: float


@typechecked
class ConditionData:
    """A representation of the condition base class."""

    def __init__(self, *, data: ConditionDataModel):
        self.cloudcover = data["cloudcover"]
        self.cloud_area_fraction = data["cloud_area_fraction"]
        self.cloud_area_fraction_high = data["cloud_area_fraction_high"]
        self.cloud_area_fraction_low = data["cloud_area_fraction_low"]
        self.cloud_area_fraction_medium = data["cloud_area_fraction_medium"]
        self.fog_area_fraction = data["fog_area_fraction"]
        self.fog2m = data["fog2m"]
        self._seeing = data["seeing"]
        self._transparency = data["transparency"]
        self._lifted_index = data["lifted_index"]
        self.condition_percentage = data["condition_percentage"]
        self.rh2m = data["rh2m"]
        self.wind_speed = data["wind_speed"]
        self.wind_from_direction = data["wind_from_direction"]
        self.temp2m = data["temp2m"]
        self._dewpoint2m = data["dewpoint2m"]
        self._weather = data["weather"]
        self._weather6 = data["weather6"]
        self.precipitation_amount = data["precipitation_amount"]
        self.precipitation_amount6 = data["precipitation_amount6"]
        self.moon_altitude = data["moon_altitude"]
        self.moon_illuminance = data["moon_illuminance"]
        self.aerosol_optical_depth = data["aerosol_optical_depth"]

    # #########################################################################
    # Condition
    # #########################################################################
    @property
    def cloudcover_percentage(self) -> int:
        """Return Cloud Cover Percentage."""

        return int(self.cloudcover)

    @property
    def cloudless_percentage(self) -> int:
        """Return Cloudless Percentage."""

        return 100 - int(self.cloudcover)

    @property
    def cloud_area_fraction_percentage(self) -> int:
        """Return Cloud Cover Percentage."""

        return int(self.cloud_area_fraction)

    @property
    def cloud_area_fraction_high_percentage(self) -> int:
        """Return Cloud Cover Percentage."""

        return int(self.cloud_area_fraction_high)

    @property
    def cloud_area_fraction_medium_percentage(self) -> int:
        """Return Cloud Cover Percentage."""

        return int(self.cloud_area_fraction_medium)

    @property
    def cloud_area_fraction_low_percentage(self) -> int:
        """Return Cloud Cover Percentage."""

        return int(self.cloud_area_fraction_low)

    @property
    def fog_area_fraction_percentage(self) -> int:
        """Return Fog Area Percentage."""

        return int(self.fog_area_fraction)

    @property
    def fog2m_area_fraction_percentage(self) -> int:
        """Return Fog Density Percentage."""

        return int(self.fog2m)

    @property
    def seeing(self) -> float:
        """Return Seeing."""

        return round(self._seeing, 2)

    @seeing.setter
    def seeing(self, new_value: float):
        """Never called"""
        self._seeing = new_value

    @property
    def seeing_percentage(self) -> int:
        """Return Seeing Percentage."""

        return int(100 - self._seeing * 100 / SEEING_MAX)

    @property
    def transparency(self) -> float:
        """Return Transparency."""

        return round(self._transparency, 2)

    @transparency.setter
    def transparency(self, new_value: float):
        """Never called"""
        self._transparency = new_value

    @property
    def transparency_percentage(self) -> int:
        """Return Transparency."""

        return int(100 - self._transparency * 100 / MAG_DEGRATION_MAX)

    @property
    def lifted_index(self) -> float:
        """Return Lifted Index."""

        return round(self._lifted_index, 2)

    @lifted_index.setter
    def lifted_index(self, new_value: float):
        """Never called"""
        self._lifted_index = new_value

    @property
    def wind10m_speed(self) -> float:
        """Return 10m Wind Speed."""

        return self.wind_speed

    @property
    def calm_percentage(self) -> int:
        """Return 10m Wind Speed."""

        return int(100 - self.wind_speed * (100 / WIND10M_MAX))

    @property
    def wind10m_direction(self) -> str:
        """Return 10m Wind Direction."""

        direction = self.wind_from_direction
        direction += 22.5
        direction = direction % 360
        direction = int(direction / 45)  # values 0 to 7
        return WIND10M_DIRECTON[max(0, min(7, direction))]

    @property
    def dewpoint2m(self) -> float:
        """Return 2m Dew Point."""

        return round(self._dewpoint2m, 1)

    @dewpoint2m.setter
    def dewpoint2m(self, new_value: float):
        """Never called"""
        self._dewpoint2m = new_value

    @property
    def weather(self) -> str:
        """Return Current Weather."""

        return self._weather.replace("_", " ").capitalize()

    @weather.setter
    def weather(self, new_value: float):
        """Never called"""
        self._weather = new_value

    @property
    def weather6(self) -> str:
        """Return Current Weather."""

        return self._weather6.replace("_", " ").capitalize()

    @weather6.setter
    def weather6(self, new_value: float):
        """Never called"""
        self._weather6 = new_value


class UpTonightDSODataModel(TypedDict):
    """Model for DSO objects"""

    id: str
    target_name: str
    type: str
    constellation: str
    size: float
    visual_magnitude: float
    meridian_transit: datetime | str
    meridian_antitransit: datetime | str
    foto: float


@typechecked
class UpTonightDSOData:
    """A representation of uptonight DSO."""

    def __init__(self, *, data: UpTonightDSODataModel):
        self.id = data["id"]
        self.target_name = data["target_name"]
        self.type = data["type"]
        self.constellation = data["constellation"]
        self.size = data["size"]
        self.visual_magnitude = data["visual_magnitude"]
        self.meridian_transit = data["meridian_transit"]
        self.meridian_antitransit = data["meridian_antitransit"]
        self.foto = data["foto"]


class UpTonightBodiesDataModel(TypedDict):
    """Model for bodies"""

    target_name: str
    max_altitude: float
    azimuth: float
    max_altitude_time: datetime | str
    visual_magnitude: float
    meridian_transit: datetime | str
    foto: float


@typechecked
class UpTonightBodiesData:
    """A representation of uptonight bodies."""

    def __init__(self, *, data: UpTonightBodiesDataModel):
        self.target_name = data["target_name"]
        self.max_altitude = data["max_altitude"]
        self.azimuth = data["azimuth"]
        self.max_altitude_time = data["max_altitude_time"]
        self.visual_magnitude = data["visual_magnitude"]
        self.meridian_transit = data["meridian_transit"]
        self.foto = data["foto"]


class UpTonightCometsDataModel(TypedDict):
    """Model for comets"""

    designation: str
    distance_au_earth: float
    distance_au_sun: float
    absolute_magnitude: float
    visual_magnitude: float
    altitude: float
    azimuth: float
    rise_time: datetime | str
    set_time: datetime | str


@typechecked
class UpTonightCometsData:
    """A representation of uptonight comets."""

    def __init__(self, *, data: UpTonightCometsDataModel):
        self.designation = data["designation"]
        self.distance_au_earth = data["distance_au_earth"]
        self.distance_au_sun = data["distance_au_sun"]
        self.absolute_magnitude = data["absolute_magnitude"]
        self.visual_magnitude = data["visual_magnitude"]
        self.altitude = data["altitude"]
        self.azimuth = data["azimuth"]
        self.rise_time = data["rise_time"]
        self.set_time = data["set_time"]


class LocationDataModel(TypedDict):
    """Model for location conditions data"""

    time_data: TimeData
    time_shift: int
    forecast_length: int
    location_data: GeoLocationData
    sun_data: SunData
    moon_data: MoonData
    darkness_data: DarknessData
    night_duration_astronomical: float
    deepsky_forecast: list
    condition_data: ConditionData
    gfs_supplementary_data: bool
    imaging_window: ImagingWindow | None
    dew_risk_from: datetime | None
    uptonight: list
    uptonight_bodies: list
    uptonight_comets: list


@typechecked
class LocationData:
    """A representation of the Location AstroWeather Data."""

    def __init__(self, *, data: LocationDataModel):
        self.time_data = data["time_data"]
        self.time_shift = data["time_shift"]
        self.forecast_length = data["forecast_length"]
        self.location_data = data["location_data"]
        self.sun_data = data["sun_data"]
        self.moon_data = data["moon_data"]
        self.darkness_data = data["darkness_data"]
        self.night_duration_astronomical = data["night_duration_astronomical"]
        self.deepsky_forecast = data["deepsky_forecast"]
        self.condition_data = data["condition_data"]
        self.gfs_supplementary_data = data["gfs_supplementary_data"]
        self._imaging_window = data["imaging_window"]
        self._dew_risk_from = data["dew_risk_from"]
        self._uptonight = data["uptonight"]
        self._uptonight_bodies = data["uptonight_bodies"]
        self._uptonight_comets = data["uptonight_comets"]

    # #########################################################################
    # Time data
    # #########################################################################
    @property
    def forecast_time(self) -> datetime:
        return self.time_data.forecast_time

    # #########################################################################
    # Location
    # #########################################################################
    @property
    def latitude(self) -> float:
        """Return Latitude."""

        return self.location_data.latitude

    @property
    def longitude(self) -> float:
        """Return Longitude."""

        return self.location_data.longitude

    @property
    def elevation(self) -> float:
        """Return Elevation."""

        return self.location_data.elevation

    # #########################################################################
    # Condition
    # #########################################################################
    @property
    def wind10m_speed_plain(self) -> str:
        """Return wind speed plain."""

        wind_speed_value = 0
        for (start, end), derate in zip(WIND10M_RANGE, WIND10M_VALUE):
            if start <= self.condition_data.wind_speed <= end:
                wind_speed_value = derate

        return WIND10M_PLAIN[max(0, min(7, wind_speed_value - 1))]

    @property
    def lifted_index_plain(self) -> str:
        """Return Lifted Index plain."""

        lifted_index_value = 0
        for (start, end), derate in zip(LIFTED_INDEX_RANGE, LIFTED_INDEX_VALUE):
            if start <= self.condition_data.lifted_index <= end:
                lifted_index_value = derate

        return LIFTED_INDEX_PLAIN[max(0, min(7, lifted_index_value - 1))]

    @property
    def deep_sky_view(self) -> bool:
        """Return True if Deep Sky should be possible."""

        if self.condition_percentage >= DEEP_SKY_THRESHOLD:
            return True
        return False

    @property
    def condition_plain(self) -> str:
        """Return Current View Conditions."""

        if self.condition_percentage > 80:
            return CONDITION_PLAIN[0].capitalize()
        if self.condition_percentage > 60:
            return CONDITION_PLAIN[1].capitalize()
        if self.condition_percentage > 40:
            return CONDITION_PLAIN[2].capitalize()
        if self.condition_percentage > 20:
            return CONDITION_PLAIN[3].capitalize()
        return CONDITION_PLAIN[4].capitalize()

    @property
    def condition_percentage(self) -> int:
        return self.condition_data.condition_percentage

    @property
    def cloudcover_percentage(self) -> int:
        return self.condition_data.cloudcover_percentage

    @property
    def cloudless_percentage(self) -> int:
        return self.condition_data.cloudless_percentage

    @property
    def cloud_area_fraction_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_percentage

    @property
    def cloud_area_fraction_high_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_high_percentage

    @property
    def cloud_area_fraction_medium_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_medium_percentage

    @property
    def cloud_area_fraction_low_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_low_percentage

    @property
    def fog_area_fraction_percentage(self) -> int:
        return self.condition_data.fog_area_fraction_percentage

    @property
    def fog2m_area_fraction_percentage(self) -> int:
        return self.condition_data.fog2m_area_fraction_percentage

    @property
    def seeing(self) -> float:
        return self.condition_data.seeing

    @property
    def seeing_percentage(self) -> int:
        return self.condition_data.seeing_percentage

    @property
    def transparency(self) -> float:
        return self.condition_data.transparency

    @property
    def transparency_percentage(self) -> int:
        return self.condition_data.transparency_percentage

    @property
    def lifted_index(self) -> float:
        return self.condition_data.lifted_index

    @property
    def calm_percentage(self) -> int:
        return self.condition_data.calm_percentage

    @property
    def wind10m_direction(self) -> str:
        return self.condition_data.wind10m_direction

    @property
    def wind10m_speed(self) -> float:
        return self.condition_data.wind10m_speed

    @property
    def temp2m(self) -> float:
        return self.condition_data.temp2m

    @property
    def rh2m(self) -> float:
        return self.condition_data.rh2m

    @property
    def dewpoint2m(self) -> float:
        return self.condition_data.dewpoint2m

    @property
    def weather(self) -> str:
        return self.condition_data.weather

    @property
    def weather6(self) -> str:
        return self.condition_data.weather6

    @property
    def precipitation_amount(self) -> float:
        return self.condition_data.precipitation_amount

    @property
    def precipitation_amount6(self) -> float:
        return self.condition_data.precipitation_amount6

    # #########################################################################
    # Sun
    # #########################################################################
    @property
    def sun_altitude(self) -> float:
        """Return Sun Altitude."""

        return round(self.sun_data.altitude, 3)

    @property
    def sun_azimuth(self) -> float:
        """Return sun Azimuth."""

        return round(self.sun_data.azimuth, 3)

    @property
    def sun_next_rising_astro(self) -> datetime:
        """Return Sun Next Rising Astronomical."""

        return self.sun_data.next_rising_astro

    @property
    def sun_next_rising(self) -> datetime:
        """Return Sun Next Rising Civil (start of civil twilight, -6 degrees).

        For the actual sunrise use sun_next_sunrise.
        """

        return self.sun_data.next_rising_civil

    @property
    def sun_next_sunrise(self) -> datetime:
        """Return the actual Sun Next Rising (apparent horizon, -0:50)."""

        return self.sun_data.next_rising_visual

    @property
    def sun_next_rising_nautical(self) -> datetime:
        """Return Sun Next Rising Nautical."""

        return self.sun_data.next_rising_nautical

    @property
    def sun_next_setting_astro(self) -> datetime:
        """Return Sun Next Setting Astronomical."""

        return self.sun_data.next_setting_astro

    @property
    def sun_next_setting(self) -> datetime:
        """Return Sun Next Setting Civil (end of civil twilight, -6 degrees).

        For the actual sunset use sun_next_sunset.
        """

        return self.sun_data.next_setting_civil

    @property
    def sun_next_sunset(self) -> datetime:
        """Return the actual Sun Next Setting (apparent horizon, -0:50)."""

        return self.sun_data.next_setting_visual

    @property
    def sun_next_setting_nautical(self) -> datetime:
        """Return Sun Next Setting Nautical."""

        return self.sun_data.next_setting_nautical

    @property
    def sun_constellation(self) -> str:
        """Return Sun Constellation."""

        return self.sun_data.constellation

    # #########################################################################
    # Moon
    # #########################################################################
    @property
    def moon_altitude(self) -> float:
        """Return Moon Altitude."""

        return round(self.moon_data.altitude, 3)

    @property
    def moon_angular_size(self) -> float:
        """Return Moon Angular Size in Minutes."""

        return round(self.moon_data.angular_size, 3)

    @property
    def moon_azimuth(self) -> float:
        """Return Moon Azimuth."""

        return round(self.moon_data.azimuth, 3)

    @property
    def moon_distance_km(self) -> float:
        """Return Moon Distance in km."""

        return round(self.moon_data.distance_km, 0)

    @property
    def moon_next_full_moon(self) -> datetime:
        """Return Moon Next Full Moon."""

        return self.moon_data.next_full_moon

    @property
    def moon_next_new_moon(self) -> datetime:
        """Return Moon Next New Moon."""

        return self.moon_data.next_new_moon

    @property
    def moon_next_rising(self) -> datetime:
        """Return Moon Next Rising."""

        return self.moon_data.next_rising

    @property
    def moon_next_setting(self) -> datetime:
        """Return Moon Next Setting."""

        return self.moon_data.next_setting

    @property
    def moon_next_transit(self) -> datetime | None:
        """Return Moon Next Transit (culmination, highest point in the sky)."""

        return self.moon_data.next_transit

    @property
    def moon_transit_altitude(self) -> float | None:
        """Return Moon Altitude at the Next Transit in degrees."""

        if self.moon_data.transit_altitude is None:
            return None
        return round(self.moon_data.transit_altitude, 3)

    @property
    def moon_phase(self) -> float:
        """Return Moon Phase."""

        return round(self.moon_data.phase, 1)

    @property
    def moon_icon(self) -> str:
        """Return Moon Phase."""

        return self.moon_data.icon

    @property
    def moon_relative_size(self) -> float:
        """Return Moon Relative Size in %."""

        return round(self.moon_data.relative_size * 100 - 100, 3)

    @property
    def moon_relative_distance(self) -> float:
        """Return Moon Relative Distance in %."""

        return round(self.moon_data.relative_distance * 100 - 100, 3)

    @property
    def moon_constellation(self) -> str:
        """Return Moon Constellation."""

        return self.moon_data.constellation

    @property
    def moon_next_dark_night(self) -> datetime:
        """Returns the next dark night."""

        return self.moon_data.next_dark_night

    # #########################################################################
    # Darkness
    # #########################################################################
    @property
    def deep_sky_darkness_moon_rises(self) -> bool:
        """Returns true if moon rises during astronomical night."""

        return self.darkness_data.deep_sky_darkness_moon_rises

    @property
    def deep_sky_darkness_moon_sets(self) -> bool:
        """Returns true if moon sets during astronomical night."""

        return self.darkness_data.deep_sky_darkness_moon_sets

    @property
    def deep_sky_darkness_moon_always_up(self) -> bool:
        """Returns true if moon is up during astronomical night."""

        return self.darkness_data.deep_sky_darkness_moon_always_up

    @property
    def deep_sky_darkness_moon_always_down(self) -> bool:
        """Returns true if moon is down during astronomical night."""

        return self.darkness_data.deep_sky_darkness_moon_always_down

    @property
    def deep_sky_darkness(self) -> float:
        """Returns the remaining timespan of deep sky darkness."""

        return self.darkness_data.deep_sky_darkness

    # #########################################################################
    # Deep Sky Forecast
    # #########################################################################
    @property
    def deepsky_forecast_today(self) -> int:
        """Return Forecas Today in Percent."""

        nightly_condition_sum = 0
        if len(self.deepsky_forecast) > 0:
            for nightly_condition in self.deepsky_forecast[0].nightly_conditions:
                nightly_condition_sum += nightly_condition
            return int(round(nightly_condition_sum / len(self.deepsky_forecast[0].nightly_conditions)))

    @property
    def deepsky_forecast_today_dayname(self):
        """Return Forecast Todays Dayname."""

        if len(self.deepsky_forecast) > 0:
            nightly_conditions = self.deepsky_forecast[0]
            return nightly_conditions.dayname

    @property
    def deepsky_forecast_today_plain(self):
        """Return Forecast Today."""

        out = ""
        if len(self.deepsky_forecast) > 0:
            for nightly_condition in self.deepsky_forecast[0].nightly_conditions:
                out += CONDITION[4 - math.floor(nightly_condition / 20)].capitalize()
        return out

    @property
    def deepsky_forecast_today_desc(self):
        """Return Forecast Today Description."""

        if len(self.deepsky_forecast) > 0:
            nightly_conditions = self.deepsky_forecast[0]
            return nightly_conditions.weather.replace("_", " ").capitalize()

    @property
    def deepsky_forecast_today_precipitation_amount6(self) -> float:
        """Return Forecast Today Precipitation Amount6."""

        if len(self.deepsky_forecast) > 0:
            nightly_conditions = self.deepsky_forecast[0]
            return nightly_conditions.precipitation_amount6

    @property
    def deepsky_forecast_tomorrow(self) -> int:
        """Return Forecas Tomorrow in Percentt."""

        nightly_condition_sum = 0
        if len(self.deepsky_forecast) > 1:
            for nightly_condition in self.deepsky_forecast[1].nightly_conditions:
                nightly_condition_sum += nightly_condition
            return int(round(nightly_condition_sum / len(self.deepsky_forecast[1].nightly_conditions)))

    @property
    def deepsky_forecast_tomorrow_dayname(self):
        """Return Forecast Todays Dayname."""

        if len(self.deepsky_forecast) > 1:
            nightly_conditions = self.deepsky_forecast[1]
            return nightly_conditions.dayname

    @property
    def deepsky_forecast_tomorrow_plain(self):
        """Return Forecast Tomorrow."""

        out = ""
        if len(self.deepsky_forecast) > 1:
            for nightly_condition in self.deepsky_forecast[1].nightly_conditions:
                out += CONDITION[4 - math.floor(nightly_condition / 20)].capitalize()
        return out

    @property
    def deepsky_forecast_tomorrow_desc(self):
        """Return Forecast Tomorrow Description."""

        if len(self.deepsky_forecast) > 1:
            nightly_conditions = self.deepsky_forecast[1]
            return nightly_conditions.weather.replace("_", " ").capitalize()

    @property
    def deepsky_forecast_tomorrow_precipitation_amount6(self) -> float:
        """Return Forecast Today Precipitation Amount6."""

        if len(self.deepsky_forecast) > 0:
            nightly_conditions = self.deepsky_forecast[1]
            return nightly_conditions.precipitation_amount6

    # #########################################################################
    # Night planning
    # #########################################################################
    @property
    def imaging_window_start(self) -> datetime | None:
        """Return the start of tonight's best imaging window."""

        return self._imaging_window.start if self._imaging_window is not None else None

    @property
    def imaging_window_end(self) -> datetime | None:
        """Return the end of tonight's best imaging window."""

        return self._imaging_window.end if self._imaging_window is not None else None

    @property
    def imaging_window_duration(self) -> float | None:
        """Return the duration of tonight's best imaging window in hours."""

        if self._imaging_window is None:
            return None
        return round(self._imaging_window.duration.total_seconds() / 3600, 1)

    @property
    def imaging_window_condition(self) -> int | None:
        """Return the average condition percentage during tonight's best imaging window."""

        return self._imaging_window.condition if self._imaging_window is not None else None

    @property
    def imaging_window_active(self) -> bool:
        """Return True while the imaging window is running."""

        if self._imaging_window is None:
            return False
        return self._imaging_window.start <= datetime.now(UTC) < self._imaging_window.end

    @property
    def dew_spread(self) -> float:
        """Return the spread between temperature and dew point."""

        return round(self.temp2m - self.dewpoint2m, 1)

    @property
    def dew_risk(self) -> bool:
        """Return True if dew is likely to form."""

        return self.temp2m - self.dewpoint2m < DEW_SPREAD_THRESHOLD

    @property
    def dew_risk_from(self) -> datetime | None:
        """Return when the dew risk begins during the rest of tonight."""

        return self._dew_risk_from

    # #########################################################################
    # UpTonight
    # #########################################################################
    @property
    def uptonight(self) -> int:
        """Return the number of best DSOs for tonight."""

        return len(self._uptonight)

    @property
    def uptonight_list(self) -> list[UpTonightDSOData]:
        """Return the list of UpTonight targets."""

        return self._uptonight

    # #########################################################################
    # UpTonight Bodies
    # #########################################################################
    @property
    def uptonight_bodies(self) -> int:
        """Return the number of best BODIEs for tonight."""

        return len(self._uptonight_bodies)

    @property
    def uptonight_bodies_list(self) -> list[UpTonightBodiesData]:
        """Return the list of UpTonight bodies."""

        return self._uptonight_bodies

    # #########################################################################
    # UpTonight Comets
    # #########################################################################
    @property
    def uptonight_comets(self) -> int:
        """Return the number of best comets for tonight."""

        return len(self._uptonight_comets)

    @property
    def uptonight_comets_list(self) -> list[UpTonightCometsData]:
        """Return the list of UpTonight comets."""

        return self._uptonight_comets


class ForecastDataModel(TypedDict):
    """Model for forecast data"""

    time_data: TimeData
    hour: int
    condition_data: ConditionData


@typechecked
class ForecastData:
    """A representation of 3-Hour Based Forecast AstroWeather Data."""

    def __init__(self, *, data: ForecastDataModel):
        self.time_data = data["time_data"]
        self.hour = data["hour"]
        self.condition_data = data["condition_data"]

    # #########################################################################
    # Time data
    # #########################################################################
    @property
    def forecast_time(self) -> datetime:
        return self.time_data.forecast_time

    # #########################################################################
    # Forecast data
    # #########################################################################
    @property
    def deep_sky_view(self) -> bool:
        """Return True if Deep Sky should be possible."""

        if self.condition_percentage >= DEEP_SKY_THRESHOLD:
            return True
        return False

    @property
    def condition_percentage(self) -> int:
        return self.condition_data.condition_percentage

    @property
    def cloudcover_percentage(self) -> int:
        return self.condition_data.cloudcover_percentage

    @property
    def cloudless_percentage(self) -> int:
        return self.condition_data.cloudless_percentage

    @property
    def cloud_area_fraction_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_percentage

    @property
    def cloud_area_fraction_high_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_high_percentage

    @property
    def cloud_area_fraction_medium_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_medium_percentage

    @property
    def cloud_area_fraction_low_percentage(self) -> int:
        return self.condition_data.cloud_area_fraction_low_percentage

    @property
    def fog_area_fraction_percentage(self) -> int:
        return self.condition_data.fog_area_fraction_percentage

    @property
    def fog2m_area_fraction_percentage(self) -> int:
        return self.condition_data.fog2m_area_fraction_percentage

    @property
    def seeing(self) -> float:
        return self.condition_data.seeing

    @property
    def seeing_percentage(self) -> int:
        return self.condition_data.seeing_percentage

    @property
    def transparency(self) -> float:
        return self.condition_data.transparency

    @property
    def transparency_percentage(self) -> int:
        return self.condition_data.transparency_percentage

    @property
    def lifted_index(self) -> float:
        return self.condition_data.lifted_index

    @property
    def calm_percentage(self) -> int:
        return self.condition_data.calm_percentage

    @property
    def wind10m_direction(self) -> str:
        return self.condition_data.wind10m_direction

    @property
    def wind10m_speed(self) -> float:
        return self.condition_data.wind10m_speed

    @property
    def temp2m(self) -> float:
        return self.condition_data.temp2m

    @property
    def rh2m(self) -> float:
        return self.condition_data.rh2m

    @property
    def dewpoint2m(self) -> float:
        return self.condition_data.dewpoint2m

    @property
    def weather(self) -> str:
        return self.condition_data.weather

    @property
    def weather6(self) -> str:
        return self.condition_data.weather6

    @property
    def precipitation_amount(self) -> float:
        return self.condition_data.precipitation_amount

    @property
    def precipitation_amount6(self) -> float:
        return self.condition_data.precipitation_amount6

    @property
    def moon_illuminance(self) -> float:
        return self.condition_data.moon_illuminance


class NightlyConditionsDataModel(TypedDict):
    """Model for nightly conditions data"""

    dayname: str
    hour: int
    nightly_conditions: list
    weather: str
    precipitation_amount6: float


@typechecked
class NightlyConditionsData:
    """A representation of nights Sky Quality Data."""

    def __init__(self, *, data: NightlyConditionsDataModel):
        self.dayname = data["dayname"]
        self.hour = data["hour"]
        self.nightly_conditions = data["nightly_conditions"]
        self._weather = data["weather"]
        self.precipitation_amount6 = data["precipitation_amount6"]

    @property
    def weather(self) -> str:
        """Return Current Weather."""
        return self._weather.replace("_", " ").capitalize()

    @weather.setter
    def weather(self, new_value: str):
        """Never called"""
        self._weather = new_value
