from dataclasses import dataclass
import logging
import math
import time
from typing import Any, Dict

import requests

try:
    from .config import MAX_RETRIES, REQUEST_TIMEOUT, RETRY_DELAY, WEATHER_API_URL
except (ImportError, ValueError):
    from config import MAX_RETRIES, REQUEST_TIMEOUT, RETRY_DELAY, WEATHER_API_URL

logger = logging.getLogger("logitrack.api_client")


@dataclass(frozen=True)
class WeatherData:
    temperature: float
    windspeed: float
    weathercode: int = 0

    @property
    def is_severe(self) -> bool:
        return self.windspeed > 35.0


def _validate_numeric(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Invalid value for '{field_name}': expected a finite number, got {type(value).__name__}.")
    return float(value)


def parse_weather_response(payload: Any) -> WeatherData:
    if isinstance(payload, WeatherData):
        windspeed = _validate_numeric(payload.windspeed, "windspeed")
        temperature = _validate_numeric(payload.temperature, "temperature")
        if windspeed < 0:
            raise ValueError("Invalid value for 'windspeed': cannot be negative.")
        return WeatherData(temperature=temperature, windspeed=windspeed, weathercode=payload.weathercode)

    if not isinstance(payload, dict):
        raise ValueError("Invalid weather payload: expected a JSON object.")

    current = payload.get("current_weather")
    if not isinstance(current, dict):
        raise ValueError("Missing or invalid required 'current_weather' section in weather response.")

    if "windspeed" not in current:
        raise ValueError("Missing required field 'windspeed' in weather response.")
    if "temperature" not in current:
        raise ValueError("Missing required field 'temperature' in weather response.")

    windspeed = _validate_numeric(current["windspeed"], "windspeed")
    if windspeed < 0:
        raise ValueError("Invalid value for 'windspeed': cannot be negative.")

    temperature = _validate_numeric(current["temperature"], "temperature")

    raw_code = current.get("weathercode", 0)
    if raw_code is None:
        weathercode = 0
    elif isinstance(raw_code, bool) or not isinstance(raw_code, int):
        raise ValueError(f"Invalid value for 'weathercode': expected int, got {type(raw_code).__name__}.")
    else:
        weathercode = raw_code

    return WeatherData(temperature=temperature, windspeed=windspeed, weathercode=weathercode)


class WeatherApiClient:
    def __init__(
        self,
        timeout: float = REQUEST_TIMEOUT,
        max_retries: int = MAX_RETRIES,
        retry_delay: float = RETRY_DELAY,
        base_url: str = WEATHER_API_URL,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.base_url = base_url

    def fetch_weather(self, latitude: float, longitude: float) -> WeatherData:
        params: Dict[str, Any] = {
            "latitude": latitude,
            "longitude": longitude,
            "current_weather": "true",
        }

        attempt = 0
        while attempt < self.max_retries:
            try:
                response = requests.get(self.base_url, params=params, timeout=self.timeout)
                response.raise_for_status()
                raw_json = response.json()
                return parse_weather_response(raw_json)

            except (requests.Timeout, requests.ConnectionError) as e:
                attempt += 1
                logger.warning(f"Weather API connection failed. Attempt {attempt} of {self.max_retries}: {e}")
                if attempt == self.max_retries:
                    logger.error("Max retries reached. Weather API unavailable.")
                    raise ConnectionError("Weather API unavailable after retries") from e
                time.sleep(self.retry_delay)

            except requests.exceptions.HTTPError as e:
                logger.error(f"Weather API HTTP error (no retry): {e}")
                raise

            except ValueError as e:
                logger.error(f"Weather API invalid JSON or schema (no retry): {e}")
                raise