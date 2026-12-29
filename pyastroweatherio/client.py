"""Define a client to interact with weather APIs."""

import asyncio
import json
import logging
import math
import os.path
import socket
from datetime import UTC, datetime, timedelta, timezone
from json.decoder import JSONDecodeError
from typing import Dict, List, Optional

import aiofiles

import numpy as np
import pandas as pd
from aiohttp import ClientSession, ClientTimeout
from aiohttp.client import ClientResponseError
from aiohttp.client_exceptions import ClientError
from typeguard import typechecked

from pyastroweatherio.const import (
    AOD_TO_MAG_FACTOR,
    BASE_URL_MET,
    BASE_URL_OPENMETEO,
    BASE_URL_OPENMETEO_AQ,
    DEFAULT_CACHE_TIMEOUT,
    DEFAULT_CONDITION_CALM_WEIGHT,
    DEFAULT_CONDITION_CLOUDCOVER_HIGH_WEAKENING,
    DEFAULT_CONDITION_CLOUDCOVER_LOW_WEAKENING,
    DEFAULT_CONDITION_CLOUDCOVER_MEDIUM_WEAKENING,
    DEFAULT_CONDITION_CLOUDCOVER_WEIGHT,
    DEFAULT_CONDITION_FOG_WEIGHT,
    DEFAULT_CONDITION_SEEING_WEIGHT,
    DEFAULT_CONDITION_TRANSPARENCY_WEIGHT,
    DEFAULT_ELEVATION,
    DEFAULT_IMAGING_WINDOW_THRESHOLD,
    DEFAULT_LATITUDE,
    DEFAULT_LONGITUDE,
    DEFAULT_TIMEOUT,
    DEFAULT_TIMEZONE,
    FORECAST_TYPE_HOURLY,
    HEADERS,
    DEW_PENALTY_MAX,
    DEW_SPREAD_THRESHOLD,
    MAG_DEGRATION_MAX,
    MOON_PENALTY_WEIGHT,
    PRECIP_VETO_THRESHOLD,
    SEEING_MAX,
    WIND10M_MAX,
)
from pyastroweatherio.dataclasses import (
    ConditionData,
    ConditionDataModel,
    ForecastData,
    ForecastDataModel,
    GeoLocationData,
    GeoLocationDataModel,
    LocationData,
    LocationDataModel,
    NightlyConditionsData,
    NightlyConditionsDataModel,
    TimeData,
    TimeDataModel,
    UpTonightBodiesData,
    UpTonightBodiesDataModel,
    UpTonightCometsData,
    UpTonightCometsDataModel,
    UpTonightDSOData,
    UpTonightDSODataModel,
)
from pyastroweatherio.errors import OpenMeteoConnectionError, OpenMeteoError, MetnoConnectionError
from pyastroweatherio.helper_functions import (
    AstronomicalRoutines,
    AtmosphericRoutines,
)
from pyastroweatherio.night_planning import (
    HourlySample,
    ImagingWindow,
    find_dew_risk_from,
    find_imaging_window,
    keep_window_start,
)

_LOGGER = logging.getLogger(__name__)
_NOT_AVAILABLE = -9999


class AstroWeather:
    """AstroWeather Communication Client."""

    def __init__(
        self,
        session: Optional[ClientSession] = None,
        latitude=DEFAULT_LATITUDE,
        longitude=DEFAULT_LONGITUDE,
        elevation=DEFAULT_ELEVATION,
        timezone_info=DEFAULT_TIMEZONE,
        cloudcover_weight=DEFAULT_CONDITION_CLOUDCOVER_WEIGHT,
        cloudcover_high_weakening=DEFAULT_CONDITION_CLOUDCOVER_HIGH_WEAKENING,
        cloudcover_medium_weakening=DEFAULT_CONDITION_CLOUDCOVER_MEDIUM_WEAKENING,
        cloudcover_low_weakening=DEFAULT_CONDITION_CLOUDCOVER_LOW_WEAKENING,
        fog_weight=DEFAULT_CONDITION_FOG_WEIGHT,
        seeing_weight=DEFAULT_CONDITION_SEEING_WEIGHT,
        transparency_weight=DEFAULT_CONDITION_TRANSPARENCY_WEIGHT,
        calm_weight=DEFAULT_CONDITION_CALM_WEIGHT,
        uptonight_path="/conf/www",
        test_datetime=None,
        experimental_features=False,
        forecast_model=None,
        imaging_window_threshold=DEFAULT_IMAGING_WINDOW_THRESHOLD,
    ):
        if not -90 <= latitude <= 90:
            raise ValueError(f"Latitude must be between -90 and 90, got {latitude}")
        if not -180 <= longitude <= 180:
            raise ValueError(f"Longitude must be between -180 and 180, got {longitude}")
        if not -500 <= elevation <= 9000:
            raise ValueError(f"Elevation must be between -500 and 9000 meters, got {elevation}")

        self._session: ClientSession = session
        self._location_data = self._get_location(
            latitude,
            longitude,
            elevation,
            timezone_info,
        )
        self._weather_data_uptonight = {}
        self._weather_data_uptonight_bodies = {}
        self._weather_data_uptonight_comets = {}
        self._weather_data_timestamp = datetime.now() - timedelta(seconds=(DEFAULT_CACHE_TIMEOUT + 1))
        self._cloudcover_weight = cloudcover_weight
        self._cloudcover_high_weakening = cloudcover_high_weakening
        self._cloudcover_medium_weakening = cloudcover_medium_weakening
        self._cloudcover_low_weakening = cloudcover_low_weakening
        self._fog_weight = fog_weight
        self._seeing_weight = seeing_weight
        self._transparency_weight = transparency_weight
        self._calm_weight = calm_weight
        self._uptonight_path = uptonight_path
        self._test_datetime = test_datetime
        self._experimental_features = experimental_features
        self._forecast_model = forecast_model
        self._imaging_window_threshold = imaging_window_threshold
        self._imaging_window: ImagingWindow | None = None
        # Open-Meteo
        # DWD Germany: icon_seamless
        # Met.no: metno_seamless
        # NOAA U.S.: gfs_seamless
        # ECMWF: ecmwf_ifs025

        # Weather data
        self._weather_df = None

        # Whether GFS supplementary data was available in the last update
        self._has_gfs_data: bool = False

        # Forecast data and the weather data it was calculated from
        self._forecast_data = None
        self._forecast_data_timestamp = None

        # Astro Routines
        self._astro_routines = AstronomicalRoutines(
            self._location_data,
            self._test_datetime,
        )

        self._atmosphere = AtmosphericRoutines()

        self._lock = asyncio.Lock()

        if self._experimental_features:
            _LOGGER.debug(
                "experimental_features is set but no longer has any effect — improved calculations are now always active"
            )

        # Testing
        self._test_mode = False
        if self._test_datetime is not None:
            self._test_mode = True

    # #########################################################################
    # Public functions
    # #########################################################################
    @typechecked
    async def get_location_data(
        self,
    ) -> List[LocationData]:
        """Returns station Weather Forecast."""

        return await self._get_location_data()

    @typechecked
    async def get_hourly_forecast(self) -> List[ForecastData]:
        """Returns hourly Weather Forecast."""

        return await self._get_forecast_data(FORECAST_TYPE_HOURLY, 72)

    @typechecked
    async def get_deepsky_forecast(self) -> List[NightlyConditionsData]:
        """Returns Deep Sky Forecast."""

        return await self._get_deepsky_forecast()

    # #########################################################################
    # Private functions
    # #########################################################################
    async def _calculate_dew_point(self, df):
        tasks = [
            self._atmosphere.calculate_dew_point(
                temp2m=row["air_temperature"],
                rh2m=row["relative_humidity"],
            )
            for _, row in df.iterrows()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r if not isinstance(r, BaseException) else (_LOGGER.warning("Dew point calculation failed: %s", r) or float("nan")) for r in results]

    async def _calculate_seeing(self, df):
        has_pbl = "gfs_boundary_layer_height" in df.columns
        tasks = [
            self._atmosphere.calculate_seeing(
                temperature=row["air_temperature"],
                humidity=row["relative_humidity"],
                dew_point_temperature=row["dew_point_temperature"],
                wind_speed=row["wind_speed"],
                cloud_cover=row["cloud_area_fraction"],
                altitude=self._location_data.elevation,
                air_pressure_at_sea_level=row["air_pressure_at_sea_level"],
                boundary_layer_height=row["gfs_boundary_layer_height"] if has_pbl else None,
            )
            for _, row in df.iterrows()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r if not isinstance(r, BaseException) else (_LOGGER.warning("Seeing calculation failed: %s", r) or float("nan")) for r in results]

    async def _calculate_transparency(self, df):
        tasks = [
            self._atmosphere.magnitude_degradation(
                temperature=row["air_temperature"],
                humidity=row["relative_humidity"],
                dew_point_temperature=row["dew_point_temperature"],
                wind_speed=row["wind_speed"],
                cloud_cover=row["cloud_area_fraction"],
                altitude=self._location_data.elevation,
                air_pressure_at_sea_level=row["air_pressure_at_sea_level"],
            )
            for _, row in df.iterrows()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r if not isinstance(r, BaseException) else (_LOGGER.warning("Transparency calculation failed: %s", r) or float("nan")) for r in results]

    async def _calculate_lifted_index(self, df):
        # Prefer GFS NWP output; Bolton _11 approximation fills any missing slots.
        if "gfs_lifted_index" in df.columns:
            results = []
            fallback_idx = [i for i, (_, row) in enumerate(df.iterrows()) if pd.isna(row["gfs_lifted_index"])]
            if fallback_idx:
                fallback_rows = df.iloc[fallback_idx]
                fallback_tasks = [
                    self._atmosphere.calculate_lifted_index(
                        temperature=row["air_temperature"],
                        dew_point_temperature=row["dew_point_temperature"],
                        altitude=self._location_data.elevation,
                        air_pressure_at_sea_level=row["air_pressure_at_sea_level"],
                    )
                    for _, row in fallback_rows.iterrows()
                ]
                fallback_computed = await asyncio.gather(*fallback_tasks, return_exceptions=True)
                fallback_map = dict(zip(fallback_idx, fallback_computed))
            else:
                fallback_map = {}
            for i, (_, row) in enumerate(df.iterrows()):
                if not pd.isna(row["gfs_lifted_index"]):
                    results.append(float(row["gfs_lifted_index"]))
                else:
                    r = fallback_map.get(i)
                    results.append(r if not isinstance(r, BaseException) else float("nan"))
            return results
        tasks = [
            self._atmosphere.calculate_lifted_index(
                temperature=row["air_temperature"],
                dew_point_temperature=row["dew_point_temperature"],
                altitude=self._location_data.elevation,
                air_pressure_at_sea_level=row["air_pressure_at_sea_level"],
            )
            for _, row in df.iterrows()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r if not isinstance(r, BaseException) else (_LOGGER.warning("Lifted index calculation failed: %s", r) or float("nan")) for r in results]

    async def _retrieve_data(self) -> None:
        """Retrieves current data from all data sources."""
        async with self._lock:
            if ((datetime.now() - self._weather_data_timestamp).total_seconds()) > DEFAULT_CACHE_TIMEOUT:
                self._weather_data_timestamp = datetime.now()

                try:
                    weather_df_metno = await self._retrieve_data_metno()
                except MetnoConnectionError:
                    _LOGGER.warning("Could not retrieve Met.no data. Using existing data.")
                    return None

                if weather_df_metno is None:
                    _LOGGER.warning("Could not retrieve Met.no data. Using existing data.")
                    return None
                # Fetch uptonight (local I/O), Open-Meteo primary, GFS, and CAMS AOD in parallel
                uptonight_result, openmeteo_result, gfs_result, aod_result = await asyncio.gather(
                    self._retrieve_data_uptonight(),
                    self._retrieve_data_openmeteo(),
                    self._retrieve_data_gfs(),
                    self._retrieve_data_aod(),
                    return_exceptions=True,
                )

                if isinstance(openmeteo_result, BaseException):
                    _LOGGER.warning("Could not retrieve Open-Meteo data. Using existing data.")
                    return None
                weather_df_openmeteo = openmeteo_result

                if isinstance(gfs_result, BaseException):
                    _LOGGER.warning("Could not retrieve GFS supplementary data: %s", gfs_result)
                    weather_df_gfs = None
                else:
                    weather_df_gfs = gfs_result

                if isinstance(aod_result, BaseException):
                    _LOGGER.warning("Could not retrieve CAMS AOD data: %s", aod_result)
                    weather_df_aod = None
                else:
                    weather_df_aod = aod_result

                # Merge the dataframes of metno and openmeteo
                self._weather_df = weather_df_metno.merge(weather_df_openmeteo, on="time", how="left")

                # Overwrite met.no forecast with open-meteo forcast
                self._weather_df["cloud_area_fraction"] = self._weather_df["openmeteo_cloud_cover"]
                self._weather_df["cloud_area_fraction_high"] = self._weather_df["openmeteo_cloud_cover_high"]
                self._weather_df["cloud_area_fraction_medium"] = self._weather_df["openmeteo_cloud_cover_mid"]
                self._weather_df["cloud_area_fraction_low"] = self._weather_df["openmeteo_cloud_cover_low"]
                self._weather_df["relative_humidity"] = self._weather_df["openmeteo_relative_humidity_2m"]
                self._weather_df["wind_speed"] = self._weather_df["openmeteo_wind_speed_10m"]
                self._weather_df["wind_from_direction"] = self._weather_df["openmeteo_wind_direction_10m"]
                self._weather_df["air_temperature"] = self._weather_df["openmeteo_temperature_2m"]
                self._weather_df["dew_point_temperature"] = self._weather_df["openmeteo_dew_point_2m"]
                self._weather_df["precipitation_amount"] = self._weather_df["openmeteo_precipitation"]
                self._weather_df = self._weather_df.drop(
                    [
                        "openmeteo_cloud_cover",
                        "openmeteo_cloud_cover_high",
                        "openmeteo_cloud_cover_mid",
                        "openmeteo_cloud_cover_low",
                        "openmeteo_relative_humidity_2m",
                        "openmeteo_wind_speed_10m",
                        "openmeteo_wind_direction_10m",
                        "openmeteo_temperature_2m",
                        "openmeteo_dew_point_2m",
                        "openmeteo_precipitation",
                    ],
                    axis=1,
                )

                # Merge GFS supplementary data (lifted_index, cape, boundary_layer_height, visibility)
                if weather_df_gfs is not None:
                    self._weather_df = self._weather_df.merge(weather_df_gfs, on="time", how="left")
                    self._has_gfs_data = True
                else:
                    for col in ("gfs_lifted_index", "gfs_cape", "gfs_boundary_layer_height", "gfs_visibility"):
                        self._weather_df[col] = float("nan")
                    self._has_gfs_data = False

                # Merge CAMS AOD data (aerosol optical depth)
                if weather_df_aod is not None:
                    self._weather_df = self._weather_df.merge(weather_df_aod, on="time", how="left")
                else:
                    self._weather_df["aerosol_optical_depth"] = float("nan")

                # Clean up rows with missing values
                self._weather_df = self._weather_df.dropna(subset=["air_temperature"])
                self._weather_df = self._weather_df.dropna(subset=["next_6h_symbol_code"])
                self._weather_df = self._weather_df.dropna(subset=["precipitation_amount"])

                self._weather_df["time_diff"] = self._weather_df["time"].diff()
                threshold = pd.Timedelta(hours=1)
                cutoff_index = self._weather_df[self._weather_df["time_diff"] > threshold].index.min()
                if pd.notna(cutoff_index):  # Check if there's a cutoff
                    self._weather_df = self._weather_df.loc[: cutoff_index - 1]
                self._weather_df = self._weather_df.drop(columns=["time_diff"])

                # Check if we got dew point temperatures. If not calculate them.
                has_nan_or_none = self._weather_df["dew_point_temperature"].isnull().any()
                if has_nan_or_none:
                    _LOGGER.warning(
                        f"Column 'dew_point_temperature' has NaN or None: {has_nan_or_none}. Calculating dew points."
                    )
                    self._weather_df["dew_point_temperature"] = await self._calculate_dew_point(self._weather_df)

                # Calculate atmosphere
                self._weather_df["seeing"] = await self._calculate_seeing(self._weather_df)
                self._weather_df["transparency"] = await self._calculate_transparency(self._weather_df)
                self._weather_df["lifted_index"] = await self._calculate_lifted_index(self._weather_df)

                self._weather_df = self._weather_df.set_index("time")
                self._test_weather_df()
            else:
                _LOGGER.debug("Using cached data")

    @typechecked
    def _get_location(
        self,
        latitude,
        longitude,
        elevation,
        timezone_info,
    ) -> GeoLocationData | None:
        """Returns a validated GeoLocation data object"""

        geolocation = GeoLocationDataModel(
            {
                "latitude": latitude,
                "longitude": longitude,
                "elevation": elevation,
                "timezone_info": timezone_info,
            }
        )

        try:
            return GeoLocationData(data=geolocation)
        except TypeError as ve:
            _LOGGER.error(f"Failed to parse geo location data: {geolocation}")
            _LOGGER.error(ve)
            return None

    @typechecked
    async def _get_condition(
        self,
        time,
    ) -> ConditionData | None:
        """Returns a validated Weather Conditions data object"""

        # Return row from dataframe
        ts = pd.Timestamp(time).replace(minute=0, second=0, microsecond=0)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        row = self._weather_df.loc[ts]

        cloudcover = float(row["cloud_area_fraction"])
        cloud_area_fraction = float(row["cloud_area_fraction"])
        cloudcover_high = float(row["cloud_area_fraction_high"])
        cloudcover_medium = float(row["cloud_area_fraction_medium"])
        cloudcover_low = float(row["cloud_area_fraction_low"])
        fog = float(row["fog_area_fraction"])
        rh2m = float(row["relative_humidity"])
        wind_speed = float(row["wind_speed"])
        wind_from_direction = float(row["wind_from_direction"])
        temp2m = float(row["air_temperature"])
        dewpoint2m = float(row["dew_point_temperature"])
        weather = str(row["next_1h_symbol_code"])
        weather6 = str(row["next_6h_symbol_code"])
        precipitation_amount = float(row["next_1h_precipitation_amount"])
        precipitation_amount6 = float(row["next_6h_precipitation_amount"])
        seeing = float(row["seeing"])
        transparency = float(row["transparency"])
        lifted_index = float(row["lifted_index"])

        # Incorporate CAMS AOD into transparency (Bouguer-Lambert at zenith).
        # AOD drives the effective transparency when aerosols cause more extinction
        # than the modelled value from humidity/seeing/etc.
        raw_aod = row.get("aerosol_optical_depth", float("nan"))
        aod = float(raw_aod) if raw_aod is not None and not (isinstance(raw_aod, float) and math.isnan(raw_aod)) else float("nan")
        if not math.isnan(aod):
            aod_mag = min(aod * AOD_TO_MAG_FACTOR, MAG_DEGRATION_MAX)
            transparency = max(transparency, aod_mag)
        aerosol_optical_depth = aod if not math.isnan(aod) else 0.0

        # Calculate Fog Density: GFS visibility takes priority when available.
        gfs_vis = row.get("gfs_visibility", float("nan"))
        gfs_vis = float(gfs_vis) if gfs_vis is not None else float("nan")
        if not math.isnan(gfs_vis):
            # Map GFS visibility (m) to fog density [0, 1]: 0 m = dense fog, ≥10 km = clear
            fog2m = max(0.0, min(100.0, (1.0 - gfs_vis / 10000.0) * 100.0))
        else:
            fog2m = await self._atmosphere.calculate_fog_density(temp2m, rh2m, dewpoint2m, wind_speed) * 100

        # Moon position at this specific forecast timestamp (not "now")
        forecast_dt = ts.to_pydatetime().replace(tzinfo=None)
        moon_altitude = self._astro_routines.moon_altitude_at(forecast_dt)
        moon_illuminance = self._astro_routines.moon_illuminance_at(forecast_dt)

        condition = ConditionDataModel(
            {
                "cloudcover": cloudcover,
                "cloud_area_fraction": cloud_area_fraction,
                "cloud_area_fraction_high": cloudcover_high,
                "cloud_area_fraction_low": cloudcover_low,
                "cloud_area_fraction_medium": cloudcover_medium,
                "fog_area_fraction": max(fog, fog2m),
                "fog2m": fog2m,
                "seeing": seeing,
                "transparency": transparency,
                "lifted_index": lifted_index,
                "condition_percentage": await self._calc_condition_percentage(
                    cloudcover_high=cloudcover_high,
                    cloudcover_medium=cloudcover_medium,
                    cloudcover_low=cloudcover_low,
                    fog=fog,
                    fog2m=fog2m,
                    seeing=seeing,
                    transparency=transparency,
                    wind_speed=wind_speed,
                    precipitation_amount=precipitation_amount,
                    moon_illuminance=moon_illuminance,
                    temp2m=temp2m,
                    dewpoint2m=dewpoint2m,
                ),
                "rh2m": rh2m,
                "wind_speed": wind_speed,
                "wind_from_direction": wind_from_direction,
                "temp2m": temp2m,
                "dewpoint2m": dewpoint2m,
                "weather": weather,
                "weather6": weather6,
                "precipitation_amount": precipitation_amount,
                "precipitation_amount6": precipitation_amount6,
                "moon_altitude": moon_altitude,
                "moon_illuminance": moon_illuminance,
                "aerosol_optical_depth": aerosol_optical_depth,
            }
        )

        try:
            return ConditionData(data=condition)
        except TypeError as ve:
            _LOGGER.error(f"Failed to parse condition data: {condition}")
            _LOGGER.error(ve)
            return None

    @typechecked
    async def _calc_condition_percentage(
        self,
        cloudcover_high,
        cloudcover_medium,
        cloudcover_low,
        fog,
        fog2m,
        seeing,
        transparency,
        wind_speed,
        precipitation_amount,
        moon_illuminance,
        temp2m,
        dewpoint2m,
    ) -> int:
        """Return condition [0..100] based on cloud cover, fog, seeing, transparency,
        wind, precipitation, moon illuminance, and dew risk."""

        # Hard veto: any measurable precipitation makes observing impossible.
        if precipitation_amount >= PRECIP_VETO_THRESHOLD:
            return 0

        # Guard against NaN from failed atmospheric calculations.
        # Seeing and transparency use worst-case so a data gap never produces an
        # optimistic score; fog defaults to 0 (unknown ≠ foggy).
        if math.isnan(seeing):
            seeing = SEEING_MAX
        if math.isnan(transparency):
            transparency = MAG_DEGRATION_MAX
        if math.isnan(fog):
            fog = 0.0
        if math.isnan(fog2m):
            fog2m = 0.0

        # Non-linear normalisation to [0..100], higher = worse.
        # Power > 1 means excellent values barely penalise; poor values dominate.
        seeing_norm = (seeing / SEEING_MAX) ** 2 * 100
        transparency_norm = (transparency / MAG_DEGRATION_MAX) ** 1.5 * 100
        wind_score = min(wind_speed / WIND10M_MAX, 1.0) * 100

        # Combined opacity of independent cloud layers: 1 - product of transmittances.
        ch = cloudcover_high * self._cloudcover_high_weakening / 100
        cm = cloudcover_medium * self._cloudcover_medium_weakening / 100
        cl = cloudcover_low * self._cloudcover_low_weakening / 100
        combined_cloudcover = (1 - (1 - ch) * (1 - cm) * (1 - cl)) * 100

        total_weight = (
            self._cloudcover_weight
            + self._fog_weight
            + self._seeing_weight
            + self._transparency_weight
            + self._calm_weight
        )
        if total_weight == 0:
            _LOGGER.warning("All condition weights are zero; returning 0")
            return 0

        fog_eff = max(fog, fog2m)

        # Weighted sum of bad factors.
        weighted_bad = (
            self._cloudcover_weight * combined_cloudcover
            + self._fog_weight * fog_eff
            + self._seeing_weight * seeing_norm
            + self._transparency_weight * transparency_norm
            + self._calm_weight * wind_score
        ) / total_weight

        # Multiplicative cloud/fog ceiling: even a perfect weighted score cannot
        # exceed what the sky clearness physically allows.
        cloud_clearness = 1.0 - combined_cloudcover / 100
        fog_clearness = 1.0 - fog_eff / 100
        max_possible = cloud_clearness * fog_clearness * 100

        # Moon penalty: illuminance proxy (phase_fraction × sin(altitude)) scaled
        # to MOON_PENALTY_WEIGHT at full moon directly overhead.
        moon_penalty = moon_illuminance * MOON_PENALTY_WEIGHT

        # Dew risk penalty: spread below DEW_SPREAD_THRESHOLD signals condensation risk.
        dew_spread = temp2m - dewpoint2m
        if dew_spread < DEW_SPREAD_THRESHOLD:
            dew_penalty = (1.0 - max(dew_spread, 0.0) / DEW_SPREAD_THRESHOLD) * DEW_PENALTY_MAX
        else:
            dew_penalty = 0.0

        condition = min(max_possible, 100.0 - weighted_bad) - moon_penalty - dew_penalty

        return max(0, min(100, int(condition)))

    @typechecked
    def _test_data(self, data, keys) -> bool:
        """Test that specific values in a dictionary are not None"""

        if not all(data[key] is not None for key in keys):
            return False
        if not all(data[key] != "NaN" for key in keys):
            return False
        return True

    def _test_weather_df(self) -> None:
        # Optional columns are intentionally NaN when their source fetch failed.
        # Warn about those once at fetch time; suppress per-cell noise here.
        _OPTIONAL_COLUMNS = {
            "gfs_lifted_index",
            "gfs_cape",
            "gfs_boundary_layer_height",
            "gfs_visibility",
            "aerosol_optical_depth",
        }

        nan_locations = self._weather_df.isna()

        core_cols = [c for c in nan_locations.columns if c not in _OPTIONAL_COLUMNS]
        result = [
            (index, col)
            for col in core_cols
            for index in nan_locations.index
            if nan_locations.at[index, col]
        ]

        if result:
            _LOGGER.warning("NaN in main dataframe found at:")
            for index, col in result:
                _LOGGER.warning(f"Column: {col}, Index: {index}")
        else:
            _LOGGER.debug("No NaN values found in main dataframe.")

    # #########################################################################
    # Data for AstroWeather
    # #########################################################################
    @typechecked
    async def _get_location_data(self) -> List[LocationData]:
        """Returns a validated LocationData data object"""

        items = []

        await self._retrieve_data()

        now = datetime.now(UTC).replace(tzinfo=None)

        if self._test_datetime is not None:
            await self._astro_routines.need_update()
        else:
            await self._astro_routines.need_update(forecast_time=now)

        forecast_time = now.replace(minute=0, second=0, microsecond=0)
        if self._test_datetime is not None:
            forecast_time = self._test_datetime.replace(minute=0, second=0, microsecond=0)
        _LOGGER.debug("Forecast time: %s", str(forecast_time))

        utc_to_local_diff = self._astro_routines.utc_to_local_diff()
        _LOGGER.debug("UTC to local diff: %s", str(utc_to_local_diff))

        if self._weather_df is None or len(self._weather_df) == 0:
            _LOGGER.error("Weather data not available")
            return []

        now_ts = pd.Timestamp(now).tz_localize("UTC").replace(minute=0, second=0, microsecond=0)
        data_index = self._weather_df.index.get_loc(now_ts) if now_ts in self._weather_df.index else 0
        _LOGGER.debug("Data index: %s", str(data_index))

        time_data = TimeDataModel(
            {
                "forecast_time": forecast_time.replace(microsecond=0, tzinfo=timezone.utc),
            }
        )

        try:
            time_data = TimeData(data=time_data)
        except TypeError as ve:
            _LOGGER.error(f"Failed to parse location data model data: {time_data}")
            _LOGGER.error(ve)

        # The night planning and the deep sky forecast need the hourly forecast of the
        # current weather data, not the one of the previous update.
        if self._forecast_data is None or self._forecast_data_timestamp != self._weather_data_timestamp:
            await self._get_forecast_data(FORECAST_TYPE_HOURLY, 72)
        imaging_window, dew_risk_from = self._plan_night(now if self._test_datetime is None else self._test_datetime)

        item = LocationDataModel(
            {
                # Time data
                "time_data": time_data,
                # Time shift to UTC
                "time_shift": await self._astro_routines.time_shift(),
                # Remaining forecast data point in met.no data
                "forecast_length": (len(self._weather_df) - data_index),
                # Location
                "location_data": self._location_data,
                # Astronomical routines
                "sun_data": await self._astro_routines.sun_data(),
                "moon_data": await self._astro_routines.moon_data(),
                "darkness_data": await self._astro_routines.darkness_data(),
                "night_duration_astronomical": await self._astro_routines.night_duration_astronomical(),
                "deepsky_forecast": await self._get_deepsky_forecast(),
                "condition_data": await self._get_condition(now),
                "gfs_supplementary_data": self._has_gfs_data,
                "imaging_window": imaging_window,
                "dew_risk_from": dew_risk_from,
                # Uptonight objects
                "uptonight": await self._get_deepsky_objects(),
                "uptonight_bodies": await self._get_bodies(),
                "uptonight_comets": await self._get_comets(),
            }
        )

        try:
            items.append(LocationData(data=item))
        except TypeError as ve:
            _LOGGER.error(f"Failed to parse location data model data: {item}")
            _LOGGER.error(ve)

        return items

    def _plan_night(self, now: datetime) -> tuple[ImagingWindow | None, datetime | None]:
        """Finds tonight's best imaging window and when dew becomes a risk."""

        now = now.replace(microsecond=0, tzinfo=UTC)
        night = self._astro_routines.night_interval()
        if night is None or not self._forecast_data:
            _LOGGER.debug("No astronomical night or no forecast data, no imaging window")
            self._imaging_window = None
            return None, None
        night_start, night_end = night

        samples = [
            HourlySample(
                time=pd.Timestamp(f.forecast_time).to_pydatetime(),
                condition=f.condition_percentage,
                dew_spread=f.condition_data.temp2m - f.condition_data.dewpoint2m,
            )
            for f in self._forecast_data
        ]

        window = find_imaging_window(samples, night_start, night_end, self._imaging_window_threshold, now)
        window = keep_window_start(self._imaging_window, window, now)
        self._imaging_window = window
        dew_risk_from = find_dew_risk_from(samples, night_start, night_end, DEW_SPREAD_THRESHOLD, now)
        _LOGGER.debug("Night %s - %s, imaging window %s, dew risk from %s", night_start, night_end, window, dew_risk_from)

        return window, dew_risk_from

    @typechecked
    async def _get_forecast_data(self, forecast_type, hours_to_show) -> List[ForecastData]:
        """Return Forecast data for the Station."""

        items = []

        await self._retrieve_data()

        now = datetime.now(UTC).replace(tzinfo=None)

        # Create items
        cnt = 0

        forecast_time = now.replace(minute=0, second=0, microsecond=0)
        if self._test_datetime is not None:
            forecast_time = self._test_datetime.replace(minute=0, second=0, microsecond=0)
        _LOGGER.debug("Forecast time: %s", str(forecast_time))

        utc_to_local_diff = self._astro_routines.utc_to_local_diff()
        _LOGGER.debug("UTC to local diff: %s", str(utc_to_local_diff))

        if self._weather_df is None or len(self._weather_df) == 0:
            _LOGGER.error("Weather data not available")
            return []

        now_ts = pd.Timestamp(now).tz_localize("UTC").replace(minute=0, second=0, microsecond=0)
        data_index = self._weather_df.index.get_loc(now_ts) if now_ts in self._weather_df.index else 0
        _LOGGER.debug("Data index: %s", str(data_index))

        for ts, row in self._weather_df.iterrows():
            forecast_time = ts.replace(microsecond=0)

            td = TimeDataModel(
                {
                    "forecast_time": forecast_time,  # timestamp
                }
            )

            try:
                time_data = TimeData(data=td)
            except TypeError as ve:
                _LOGGER.error(f"Failed to parse location data model data: {time_data}")
                _LOGGER.error(ve)

            item = None
            try:
                item = ForecastDataModel(
                    {
                        "time_data": time_data,  # Time data
                        "hour": ts.hour,  # forecast_time.hour % 24,
                        "condition_data": await self._get_condition(ts),
                    }
                )
            except KeyError as ke:
                _LOGGER.error(f"Failed to parse location data model data: {ke}")
                _LOGGER.error(ts)

            try:
                if item is not None:
                    items.append(ForecastData(data=item))
            except TypeError as ve:
                _LOGGER.error(f"Failed to parse forecast data: {item}")
                _LOGGER.error(ve)

            cnt += 1
            if cnt >= hours_to_show:
                break

        self._forecast_data = items
        self._forecast_data_timestamp = self._weather_data_timestamp

        _LOGGER.debug("Forceast Length: %s", str(len(items)))

        return items

    @typechecked
    async def _get_deepsky_forecast(self) -> List[NightlyConditionsData]:
        """Return Deepsky Forecast data."""

        items = []

        if self._forecast_data is None:
            await self._get_forecast_data(FORECAST_TYPE_HOURLY, 72)

        utc_to_local_diff = self._astro_routines.utc_to_local_diff()
        _LOGGER.debug("UTC to local diff: %s", str(utc_to_local_diff))

        # Create forecast
        forecast_dayname = ""
        start_forecast_hour = 0
        start_weather = ""
        interval_points = []
        now = datetime.now(UTC).replace(tzinfo=None)

        if self._test_datetime is not None:
            await self._astro_routines.need_update()
        else:
            await self._astro_routines.need_update(forecast_time=now)

        sun_next_setting = await self._astro_routines.sun_next_setting()
        sun_next_rising = await self._astro_routines.sun_next_rising()
        night_duration_astronomical = await self._astro_routines.night_duration_astronomical()

        start_indexes = []
        # Find start index for two nights and store the indexes
        for index, details_forecast in enumerate(self._forecast_data):
            if details_forecast.forecast_time.hour % 24 == sun_next_rising.hour and len(start_indexes) == 0:
                start_indexes.append(0)
            if details_forecast.forecast_time.hour % 24 == sun_next_setting.hour:
                start_indexes.append(index)

        forecast_data_len = len(self._forecast_data)
        for day in range(0, len(start_indexes)):
            start_forecast_hour = 0
            start_weather = ""
            interval_points = []
            start_index = start_indexes[day]
            for index in range(
                start_index,
                start_index + int(math.floor(night_duration_astronomical / 3600) + 2),
            ):
                if index >= forecast_data_len:
                    _LOGGER.debug("No more forecast data")
                    break
                details_forecast = self._forecast_data[index]

                if len(interval_points) == 0:
                    forecast_dayname = details_forecast.forecast_time.strftime("%A")
                    start_forecast_hour = details_forecast.forecast_time.hour
                    start_weather = details_forecast.weather6
                    start_precipitation_amount6 = details_forecast.precipitation_amount6

                # Calculate Condition
                if len(interval_points) <= int(math.floor(night_duration_astronomical / 3600)):
                    interval_points.append(
                        await self._calc_condition_percentage(
                            cloudcover_high=details_forecast.cloud_area_fraction_high_percentage,
                            cloudcover_medium=details_forecast.cloud_area_fraction_medium_percentage,
                            cloudcover_low=details_forecast.cloud_area_fraction_low_percentage,
                            fog=details_forecast.fog_area_fraction_percentage,
                            fog2m=details_forecast.fog2m_area_fraction_percentage,
                            seeing=details_forecast.seeing,
                            transparency=details_forecast.transparency,
                            wind_speed=details_forecast.wind10m_speed,
                            precipitation_amount=details_forecast.precipitation_amount,
                            moon_illuminance=details_forecast.moon_illuminance,
                            temp2m=details_forecast.temp2m,
                            dewpoint2m=details_forecast.dewpoint2m,
                        )
                    )

                if details_forecast.forecast_time.hour == sun_next_rising.hour or index >= (forecast_data_len - 1):
                    item = NightlyConditionsDataModel(
                        {
                            "dayname": forecast_dayname,
                            "hour": start_forecast_hour,
                            "nightly_conditions": interval_points,
                            "weather": start_weather,
                            "precipitation_amount6": start_precipitation_amount6,
                        }
                    )

                    try:
                        item = NightlyConditionsData(data=item)
                    except TypeError as ve:
                        _LOGGER.error(f"Failed to parse nightly conditions model data: {item}")
                        _LOGGER.error(ve)

                    items.append(item)

                    conditions_numeric = ""
                    for condition in interval_points:
                        conditions_numeric += str(condition) + ", "
                    _LOGGER.debug(
                        "Nightly conditions day: %s, start hour: %s, nightly conditions: %s, weather: %s, conditions numeric: %s",
                        str(forecast_dayname),
                        str(start_forecast_hour),
                        str(len(interval_points)),
                        str(start_weather),
                        conditions_numeric,
                    )

                    # Test for end of astronomical night. Will get true if we're already at night.
                    if details_forecast.forecast_time.hour % 24 == sun_next_rising.hour:
                        break
            start_index += 24

        return items

    # #########################################################################
    # UpTonight
    # #########################################################################
    @typechecked
    async def _retrieve_data_uptonight(self) -> None:
        """Retrieves current data from uptonight"""

        _LOGGER.debug("Updating data from uptonight")

        dataseries_dso = None
        dataseries_bodies = None
        dataseries_comets = None

        if os.path.exists(self._uptonight_path):
            if os.path.isfile(self._uptonight_path + "/uptonight-report.json"):
                # _LOGGER.debug(f"Uptonight report found")
                async with aiofiles.open(self._uptonight_path + "/uptonight-report.json", mode="r") as json_file:
                    contents = await json_file.read()
                dataseries_dso = json.loads(contents)
                _LOGGER.debug("Uptonight DSO imported")
            else:
                _LOGGER.debug(f"File uptonight-report.json not found in {self._uptonight_path}")

            if os.path.isfile(self._uptonight_path + "/uptonight-bodies-report.json"):
                # _LOGGER.debug(f"Uptonight report found")
                async with aiofiles.open(self._uptonight_path + "/uptonight-bodies-report.json", mode="r") as json_file:
                    contents = await json_file.read()
                dataseries_bodies = json.loads(contents)
                _LOGGER.debug("Uptonight Bodies imported")
            else:
                _LOGGER.debug(f"File uptonight-bodies-report.json not found in {self._uptonight_path}")

            if os.path.isfile(self._uptonight_path + "/uptonight-comets-report.json"):
                # _LOGGER.debug(f"Uptonight report found")
                async with aiofiles.open(self._uptonight_path + "/uptonight-comets-report.json", mode="r") as json_file:
                    contents = await json_file.read()
                dataseries_comets = json.loads(contents)
                _LOGGER.debug("Uptonight Comets imported")
            else:
                _LOGGER.debug(f"File uptonight-comets-report.json not found in {self._uptonight_path}")
        else:
            _LOGGER.debug(
                f"Path for UpTonight data not found. Current path: {self._uptonight_path}/uptonight-report.json"
            )

        self._weather_data_uptonight = dataseries_dso
        self._weather_data_uptonight_bodies = dataseries_bodies
        self._weather_data_uptonight_comets = dataseries_comets

    @typechecked
    async def _get_deepsky_objects(self) -> List[UpTonightDSOData]:
        """Return Deepsky Objects for today."""

        items = []

        # Create list of deep sky objects
        if self._weather_data_uptonight is not None:
            dso_id = self._weather_data_uptonight.get("id", {})
            dso_target_name = self._weather_data_uptonight.get("target name", {})
            dso_type = self._weather_data_uptonight.get("type", {})
            dso_constellation = self._weather_data_uptonight.get("constellation", {})
            dso_size = self._weather_data_uptonight.get("size", {})
            dso_visual_magnitude = self._weather_data_uptonight.get("mag", {})
            dso_meridian_transit = self._weather_data_uptonight.get("meridian transit", {})
            dso_meridian_antitransit = self._weather_data_uptonight.get("meridian antitransit", {})
            dso_foto = self._weather_data_uptonight.get("foto", {})

            for row in range(len(dso_target_name)):
                dso_meridian_transit_local = dso_meridian_transit.get(str(row), "")
                if dso_meridian_transit_local != "":
                    dso_meridian_transit_utc = (
                        datetime.strptime(dso_meridian_transit_local, "%m/%d/%Y %H:%M:%S")
                        - timedelta(seconds=await self._astro_routines.time_shift())
                    ).replace(tzinfo=UTC)
                else:
                    dso_meridian_transit_utc = ""

                dso_meridian_antitransit_local = dso_meridian_antitransit.get(str(row), "")
                if dso_meridian_antitransit_local != "":
                    dso_meridian_antitransit_utc = (
                        datetime.strptime(dso_meridian_antitransit_local, "%m/%d/%Y %H:%M:%S")
                        - timedelta(seconds=await self._astro_routines.time_shift())
                    ).replace(tzinfo=UTC)
                else:
                    dso_meridian_antitransit_utc = ""

                item = UpTonightDSODataModel(
                    {
                        "id": dso_id.get(str(row), ""),
                        "target_name": dso_target_name.get(str(row), ""),
                        "type": dso_type.get(str(row), ""),
                        "constellation": dso_constellation.get(str(row), ""),
                        "size": dso_size.get(str(row), 0),
                        "visual_magnitude": dso_visual_magnitude.get(str(row), 0),
                        "meridian_transit": dso_meridian_transit_utc,
                        "meridian_antitransit": dso_meridian_antitransit_utc,
                        "foto": dso_foto.get(str(row), 0),
                    }
                )
                try:
                    items.append(UpTonightDSOData(data=item))
                except TypeError as ve:
                    _LOGGER.error(f"Failed to parse deep sky object data: {item}")
                    _LOGGER.error(ve)

        return items

    @typechecked
    async def _get_bodies(self) -> List[UpTonightBodiesData]:
        """Return Bodies for today."""

        items = []

        # Create list of bodies
        if self._weather_data_uptonight_bodies is not None:
            body_target_name = self._weather_data_uptonight_bodies.get("target name", {})
            body_max_altitude = self._weather_data_uptonight_bodies.get("max altitude", {})
            body_azimuth = self._weather_data_uptonight_bodies.get("azimuth", {})
            body_max_altitude_time = self._weather_data_uptonight_bodies.get("max altitude time", {})
            body_visual_magnitude = self._weather_data_uptonight_bodies.get("visual magnitude", {})
            body_meridian_transit = self._weather_data_uptonight_bodies.get("meridian transit", {})
            body_foto = self._weather_data_uptonight_bodies.get("foto", {})

            for row in range(len(body_target_name)):
                # UpTonight delivers the time in local time zone. here we need it in UTC
                body_max_altitude_time_local = body_max_altitude_time.get(str(row), "")
                if body_max_altitude_time_local != "":
                    body_max_altitude_time_utc = (
                        datetime.strptime(body_max_altitude_time_local, "%m/%d/%Y %H:%M:%S")
                        - timedelta(seconds=await self._astro_routines.time_shift())
                    ).replace(tzinfo=UTC)
                else:
                    body_max_altitude_time_utc = ""

                body_meridian_transit_local = body_meridian_transit.get(str(row), "")
                if body_meridian_transit_local != "":
                    body_meridian_transit_utc = (
                        datetime.strptime(body_meridian_transit_local, "%m/%d/%Y %H:%M:%S")
                        - timedelta(seconds=await self._astro_routines.time_shift())
                    ).replace(tzinfo=UTC)
                else:
                    body_meridian_transit_utc = ""

                item = UpTonightBodiesDataModel(
                    {
                        "target_name": body_target_name.get(str(row), ""),
                        "max_altitude": body_max_altitude.get(str(row), 0),
                        "azimuth": body_azimuth.get(str(row), 0),
                        "max_altitude_time": body_max_altitude_time_utc,
                        "visual_magnitude": body_visual_magnitude.get(str(row), 0),
                        "meridian_transit": body_meridian_transit_utc,
                        "foto": body_foto.get(str(row), 0),
                    }
                )
                try:
                    items.append(UpTonightBodiesData(data=item))
                except TypeError as ve:
                    _LOGGER.error(f"Failed to parse bodies data: {item}")
                    _LOGGER.error(ve)

        return items

    @typechecked
    async def _get_comets(self) -> List[UpTonightCometsData]:
        """Return Comets for today."""

        items = []

        # Create list of comets
        if self._weather_data_uptonight_comets is not None:
            comet_target_name = self._weather_data_uptonight_comets.get("target name", {})
            distance_au_earth = self._weather_data_uptonight_comets.get("distance earth au", {})
            distance_au_sun = self._weather_data_uptonight_comets.get("distance sun au", {})
            absolute_magnitude = self._weather_data_uptonight_comets.get("absolute magnitude", {})
            visual_magnitude = self._weather_data_uptonight_comets.get("visual magnitude", {})
            altitude = self._weather_data_uptonight_comets.get("altitude", {})
            azimuth = self._weather_data_uptonight_comets.get("azimuth", {})
            rise_time = self._weather_data_uptonight_comets.get("rise time", {})
            set_time = self._weather_data_uptonight_comets.get("set time", {})

            for row in range(len(comet_target_name)):
                # UpTonight delivers the time in local time zone. here we need it in UTC
                rise_time_local = rise_time.get(str(row), "")
                if rise_time_local != "":
                    rise_time_local_utc = (
                        datetime.strptime(rise_time_local, "%m/%d/%Y %H:%M:%S")
                        - timedelta(seconds=await self._astro_routines.time_shift())
                    ).replace(tzinfo=UTC)
                else:
                    rise_time_local_utc = ""

                set_time_local = set_time.get(str(row), "")
                if set_time_local != "":
                    set_time_local_utc = (
                        datetime.strptime(set_time_local, "%m/%d/%Y %H:%M:%S")
                        - timedelta(seconds=await self._astro_routines.time_shift())
                    ).replace(tzinfo=UTC)
                else:
                    set_time_local_utc = ""

                item = UpTonightCometsDataModel(
                    {
                        "designation": comet_target_name.get(str(row), ""),
                        "distance_au_earth": distance_au_earth.get(str(row), 0),
                        "distance_au_sun": distance_au_sun.get(str(row), 0),
                        "absolute_magnitude": absolute_magnitude.get(str(row), 0),
                        "visual_magnitude": visual_magnitude.get(str(row), 0),
                        "altitude": altitude.get(str(row), 0),
                        "azimuth": azimuth.get(str(row), 0),
                        "rise_time": rise_time_local_utc,
                        "set_time": set_time_local_utc,
                    }
                )
                try:
                    items.append(UpTonightCometsData(data=item))
                except TypeError as ve:
                    _LOGGER.error(f"Failed to parse comets data: {item}")
                    _LOGGER.error(ve)

        return items

    # #########################################################################
    # Met.no
    # #########################################################################
    async def _retrieve_data_metno(self) -> None:
        """Retrieves current data from met."""

        _LOGGER.debug("Updating data from Met.no")

        dataseries = None

        # Testing
        if self._test_mode:
            if os.path.isfile("debug/met.json"):
                _LOGGER.debug("Reading Met.no data from file")
                with open("debug/met.json") as json_file:
                    dataseries = json.load(json_file).get("properties", {}).get("timeseries")
            else:
                json_data_metno = await self._async_request_met()
                dataseries = json_data_metno.get("properties", {}).get("timeseries")
        else:
            json_data_metno = await self._async_request_met()
            dataseries = json_data_metno.get("properties", {}).get("timeseries")

        # Flattening the data into a list of records
        records = []
        if dataseries is not None:
            for entry in dataseries:
                time = datetime.strptime(entry["time"], "%Y-%m-%dT%H:%M:%SZ").replace(
                    microsecond=0, tzinfo=timezone.utc
                )
                instant_details = entry["data"]["instant"]["details"]
                next_1h_symbol_code = entry["data"].get("next_1_hours", {}).get("summary", {}).get("symbol_code", None)
                next_6h_symbol_code = entry["data"].get("next_6_hours", {}).get("summary", {}).get("symbol_code", None)
                next_1h_precipitation_amount = (
                    entry["data"].get("next_1_hours", {}).get("details", {}).get("precipitation_amount", None)
                )
                next_6h_precipitation_amount = (
                    entry["data"].get("next_6_hours", {}).get("details", {}).get("precipitation_amount", None)
                )

                # Adding all details to a single record
                record = {
                    "time": time,
                    **instant_details,
                    "next_1h_symbol_code": next_1h_symbol_code,
                    "next_6h_symbol_code": next_6h_symbol_code,
                    "next_1h_precipitation_amount": next_1h_precipitation_amount,
                    "next_6h_precipitation_amount": next_6h_precipitation_amount,
                }
                records.append(record)

            # Convert to DataFrame
            weather_df_metno = pd.DataFrame(records)

            return weather_df_metno
        else:
            return None

    @typechecked
    async def _async_request_met(self) -> Dict:
        """Make a request against the Met.no API."""

        use_running_session = self._session and not self._session.closed

        if use_running_session:
            session = self._session
        else:
            session = ClientSession(
                timeout=ClientTimeout(total=DEFAULT_TIMEOUT),
            )

        # BASE_URL_MET = "https://api.met.no/weatherapi/locationforecast/2.0/complete?altitude=XX&lat=XX.XX&lon=XX.XX"
        url = (
            str(f"{BASE_URL_MET}")
            + "?lon="
            + str("%.1f" % round(self._location_data.longitude, 2))
            + "&lat="
            + str("%.1f" % round(self._location_data.latitude, 2))
            + "&altitude="
            + str(int(self._location_data.elevation))
        )

        try:
            _LOGGER.debug(f"Query url: {url}")
            async with session.request("get", url, headers=HEADERS) as resp:
                resp.raise_for_status()
                # plain = str(await resp.text()).replace("\n", " ")
                # data = json.loads(plain)
                data = await resp.json()

                if self._test_mode:
                    json_string = json.dumps(data)
                    with open("debug/met.json", "w") as outfile:
                        outfile.write(json_string)

                return data
        except JSONDecodeError as exception:
            _LOGGER.error(f"JSON decode error, expecting value: {exception}")
            raise MetnoConnectionError(exception) from exception
            # return {}
        except asyncio.TimeoutError as exception:
            _LOGGER.error(f"Timeout occurred while connecting to the Met.no API: {exception}")
            raise MetnoConnectionError(exception) from exception
            # return {}
        except (
            ClientError,
            ClientResponseError,
            socket.gaierror,
        ) as exception:
            _LOGGER.error(f"Error occurred while communicating with Met.no API: {exception}")
            raise MetnoConnectionError(exception) from exception
            # return {}
        finally:
            if not use_running_session:
                await session.close()

    # #########################################################################
    # Openmeteo
    # #########################################################################
    async def _retrieve_data_openmeteo(self) -> None:
        """Retrieves current data from openmeteo."""

        _LOGGER.debug("Updating data from Open-Meteo")

        use_running_session = self._session and not self._session.closed

        if use_running_session:
            session = self._session
        else:
            session = ClientSession(timeout=ClientTimeout(total=DEFAULT_TIMEOUT))

        params = {
            "latitude": self._location_data.latitude,
            "longitude": self._location_data.longitude,
            "hourly": [
                "temperature_2m",
                "relative_humidity_2m",
                "dew_point_2m",
                "precipitation",
                "cloud_cover",
                "cloud_cover_low",
                "cloud_cover_mid",
                "cloud_cover_high",
                "wind_speed_10m",
                "wind_direction_10m",
            ],
            "timezone": "UTC",
            # "temperature_unit": "C",
            "precipitation_unit": "mm",
            "wind_speed_unit": "ms",
        }
        if self._forecast_model is not None:
            params["models"] = self._forecast_model

        try:
            _LOGGER.debug(f"Query url: {BASE_URL_OPENMETEO}")
            response = await session.get(BASE_URL_OPENMETEO, params=params)
        except asyncio.TimeoutError as exception:
            _LOGGER.error(f"Timeout occurred while connecting to the Open-Meteo API: {exception}")
            raise OpenMeteoConnectionError(exception) from exception
        except (
            ClientError,
            ClientResponseError,
            socket.gaierror,
        ) as exception:
            _LOGGER.error(f"Error occurred while communicating with Open-Meteo API: {exception}")
            raise OpenMeteoConnectionError(exception) from exception
        finally:
            if not use_running_session:
                await session.close()

        content_type = response.headers.get("Content-Type", "")

        # Did we get a 4xx or 5xx?
        if (response.status // 100) in [4, 5]:
            if "application/json" in content_type:
                data = await response.json()
                response.close()
                if data.get("error") is True and (reason := data.get("reason")):
                    raise OpenMeteoError(reason)
                raise OpenMeteoError(response.status, data)
            contents = await response.read()
            response.close()
            raise OpenMeteoError(response.status, {"message": contents.decode("utf8")})

        text = await response.text()
        if "application/json" not in content_type:
            msg = "Unexpected response from the Open-Meteo API"
            raise OpenMeteoError(
                msg,
                {"Content-Type": content_type, "response": text},
            )

        # Process hourly data
        data = await response.json()
        if self._test_mode:
            json_string = json.dumps(data)
            with open("debug/openmeteo.json", "w") as outfile:
                outfile.write(json_string)

        response.close()
        hourly = data.get("hourly")

        hourly_data = {
            "time": np.array(hourly.get("time")),
            "openmeteo_temperature_2m": np.array(hourly.get("temperature_2m")),
            "openmeteo_relative_humidity_2m": np.array(hourly.get("relative_humidity_2m")),
            "openmeteo_dew_point_2m": np.array(hourly.get("dew_point_2m")),
            "openmeteo_precipitation": np.array(hourly.get("precipitation")),
            "openmeteo_cloud_cover": np.array(hourly.get("cloud_cover")),
            "openmeteo_cloud_cover_low": np.array(hourly.get("cloud_cover_low")),
            "openmeteo_cloud_cover_mid": np.array(hourly.get("cloud_cover_mid")),
            "openmeteo_cloud_cover_high": np.array(hourly.get("cloud_cover_high")),
            "openmeteo_wind_speed_10m": np.array(hourly.get("wind_speed_10m")),
            "openmeteo_wind_direction_10m": np.array(hourly.get("wind_direction_10m")),
        }

        weather_df_openmeteo = pd.DataFrame(data=hourly_data)
        weather_df_openmeteo["time"] = pd.to_datetime(weather_df_openmeteo["time"])
        weather_df_openmeteo["time"] = weather_df_openmeteo["time"].dt.tz_localize("UTC")

        return weather_df_openmeteo

    async def _retrieve_data_gfs(self) -> pd.DataFrame:
        """Fetch atmospheric stability variables from GFS via Open-Meteo.

        Always uses gfs_seamless regardless of the user's primary forecast model,
        because lifted_index, cape, boundary_layer_height, and visibility are only
        available for GFS in the Open-Meteo API.
        """
        _LOGGER.debug("Updating supplementary data from GFS")

        use_running_session = self._session and not self._session.closed
        if use_running_session:
            session = self._session
        else:
            session = ClientSession(timeout=ClientTimeout(total=DEFAULT_TIMEOUT))

        params = {
            "latitude": self._location_data.latitude,
            "longitude": self._location_data.longitude,
            "hourly": [
                "lifted_index",
                "cape",
                "boundary_layer_height",
                "visibility",
            ],
            "timezone": "UTC",
            "models": "gfs_seamless",
        }

        try:
            _LOGGER.debug(f"Query url (GFS): {BASE_URL_OPENMETEO}")
            response = await session.get(BASE_URL_OPENMETEO, params=params)
        except asyncio.TimeoutError as exception:
            _LOGGER.error(f"Timeout occurred while connecting to the Open-Meteo GFS API: {exception}")
            raise OpenMeteoConnectionError(exception) from exception
        except (
            ClientError,
            ClientResponseError,
            socket.gaierror,
        ) as exception:
            _LOGGER.error(f"Error occurred while communicating with Open-Meteo GFS API: {exception}")
            raise OpenMeteoConnectionError(exception) from exception
        finally:
            if not use_running_session:
                await session.close()

        content_type = response.headers.get("Content-Type", "")

        if (response.status // 100) in [4, 5]:
            if "application/json" in content_type:
                data = await response.json()
                response.close()
                if data.get("error") is True and (reason := data.get("reason")):
                    raise OpenMeteoError(reason)
                raise OpenMeteoError(response.status, data)
            contents = await response.read()
            response.close()
            raise OpenMeteoError(response.status, {"message": contents.decode("utf8")})

        text = await response.text()
        if "application/json" not in content_type:
            raise OpenMeteoError(
                "Unexpected response from the Open-Meteo GFS API",
                {"Content-Type": content_type, "response": text},
            )

        data = await response.json()
        if self._test_mode:
            json_string = json.dumps(data)
            with open("debug/openmeteo_gfs.json", "w") as outfile:
                outfile.write(json_string)

        response.close()
        hourly = data.get("hourly")

        hourly_data = {
            "time": np.array(hourly.get("time")),
            "gfs_lifted_index": np.array(hourly.get("lifted_index")),
            "gfs_cape": np.array(hourly.get("cape")),
            "gfs_boundary_layer_height": np.array(hourly.get("boundary_layer_height")),
            "gfs_visibility": np.array(hourly.get("visibility")),
        }

        weather_df_gfs = pd.DataFrame(data=hourly_data)
        weather_df_gfs["time"] = pd.to_datetime(weather_df_gfs["time"]).dt.tz_localize("UTC")

        return weather_df_gfs

    async def _retrieve_data_aod(self) -> pd.DataFrame:
        """Fetch hourly aerosol optical depth (AOD) from CAMS via Open-Meteo Air Quality API.

        AOD at 550 nm is a direct measure of column aerosol loading: Saharan dust,
        wildfire smoke, and volcanic ash all elevate AOD and reduce transparency.
        The value is converted to magnitude extinction via the Bouguer-Lambert law
        (mag ≈ AOD × 1.086 at zenith) in _get_condition and used to floor the
        effective transparency when aerosols cause more extinction than the
        modelled estimate from humidity / seeing / etc.

        No API key is required; the endpoint is rate-limited for reasonable use.
        Failure is non-fatal — the AOD column is filled with NaN and the existing
        transparency model is used unchanged.
        """
        _LOGGER.debug("Updating aerosol data from CAMS via Open-Meteo AQ API")

        use_running_session = self._session and not self._session.closed
        if use_running_session:
            session = self._session
        else:
            session = ClientSession(timeout=ClientTimeout(total=DEFAULT_TIMEOUT))

        params = {
            "latitude": self._location_data.latitude,
            "longitude": self._location_data.longitude,
            "hourly": ["aerosol_optical_depth"],
            "timezone": "UTC",
        }

        try:
            _LOGGER.debug(f"Query url (CAMS AOD): {BASE_URL_OPENMETEO_AQ}")
            response = await session.get(BASE_URL_OPENMETEO_AQ, params=params)
        except asyncio.TimeoutError as exception:
            _LOGGER.error(f"Timeout occurred while connecting to the Open-Meteo AQ API: {exception}")
            raise OpenMeteoConnectionError(exception) from exception
        except (
            ClientError,
            ClientResponseError,
            socket.gaierror,
        ) as exception:
            _LOGGER.error(f"Error occurred while communicating with Open-Meteo AQ API: {exception}")
            raise OpenMeteoConnectionError(exception) from exception
        finally:
            if not use_running_session:
                await session.close()

        content_type = response.headers.get("Content-Type", "")

        if (response.status // 100) in [4, 5]:
            if "application/json" in content_type:
                data = await response.json()
                response.close()
                if data.get("error") is True and (reason := data.get("reason")):
                    raise OpenMeteoError(reason)
                raise OpenMeteoError(response.status, data)
            contents = await response.read()
            response.close()
            raise OpenMeteoError(response.status, {"message": contents.decode("utf8")})

        text = await response.text()
        if "application/json" not in content_type:
            raise OpenMeteoError(
                "Unexpected response from the Open-Meteo AQ API",
                {"Content-Type": content_type, "response": text},
            )

        data = await response.json()
        if self._test_mode:
            json_string = json.dumps(data)
            with open("debug/openmeteo_aod.json", "w") as outfile:
                outfile.write(json_string)

        response.close()
        hourly = data.get("hourly")

        hourly_data = {
            "time": np.array(hourly.get("time")),
            "aerosol_optical_depth": np.array(hourly.get("aerosol_optical_depth")),
        }

        weather_df_aod = pd.DataFrame(data=hourly_data)
        weather_df_aod["time"] = pd.to_datetime(weather_df_aod["time"]).dt.tz_localize("UTC")

        return weather_df_aod
