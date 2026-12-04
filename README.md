# pyAstroWeatherIO

Wrapper for the ***MET Norway Weather*** and ***Open-Meteo*** RESTful APIs. Designed to work with Home Assistant and the custom [AstroWeather](https://github.com/mawinkler/astroweather) integration.

In addition to the weather data, some calculations for the astronomical twilight and Moon setting, rising and phase are implemented. They indicate the darkness you can expect the upcoming night.

A new addition is an experimental mode that attempts to approximate the calculation of the lifted index, seeing atmospheric transparency, and ground fog density.

## Functions

The module exposes the following function:

```python
astroweather = AstroWeather(
    session,
    latitude,
    longitude,
    elevation,
    timezone_info,
    cloudcover_weight,
    cloudcover_high_weakening,
    cloudcover_medium_weakening,
    cloudcover_low_weakening,
    fog_weight,
    seeing_weight,
    transparency_weight,
    calm_weight,
    uptonight_path,
    experimental_features,
    forecast_model="icon_seamless",
    imaging_window_threshold=60,
)

astroweather.get_location_data

astroweather.get_hourly_forecast
```

This will return a handle to the AstroWeather class and open the connection.

Besides the current conditions, the location data plans the coming night:

- **Imaging window** (`imaging_window_start`, `imaging_window_end`, `imaging_window_duration`, `imaging_window_condition`, `imaging_window_active`): the longest period of the coming astronomical night with a condition of at least `imaging_window_threshold` percent. `None` if there is no such period.
- **Dew risk** (`dew_spread`, `dew_risk`, `dew_risk_from`): the spread between temperature and dew point, whether it is below 3 °C, and when it first drops below 3 °C during the coming night.

## Setup

```sh
pip3 install .
```

## Build

```sh
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

python3 setup.py sdist
twine upload dist/*
```

## Test

```sh
python -m unittest -v tests/test_client.py
```

`tests/test_client.py` queries the live APIs. The other tests run offline, e.g.:

```sh
python -m pytest tests/test_night_planning.py
```
