from abc import ABC, abstractmethod
import math
from typing import Any, Dict, Union

try:
    from .api_client import WeatherData
    from .models import Vehicle
except (ImportError, ValueError):
    from api_client import WeatherData
    from models import Vehicle

SEVERE_WIND_THRESHOLD = 35.0
EXTREME_WEATHER_SURCHARGE = 50.0
SEVERE_CAPACITY_FACTOR = 0.8

WeatherInput = Union[WeatherData, Dict[str, Any]]


def _extract_windspeed(weather_data: WeatherInput) -> float:
    if isinstance(weather_data, WeatherData):
        raw_windspeed: Any = weather_data.windspeed
    elif isinstance(weather_data, dict):
        if "windspeed" not in weather_data:
            raise ValueError("Missing required field 'windspeed' in weather_data.")
        raw_windspeed = weather_data["windspeed"]
    else:
        raise ValueError(f"Unsupported weather_data type: {type(weather_data).__name__}.")

    if (
        isinstance(raw_windspeed, bool)
        or not isinstance(raw_windspeed, (int, float))
        or not math.isfinite(raw_windspeed)
        or raw_windspeed < 0
    ):
        raise ValueError(f"Invalid windspeed value: {raw_windspeed!r}")

    return float(raw_windspeed)


class PricingStrategy(ABC):
    @abstractmethod
    def calculate_final_cost(self, base_cost: float, weather_data: WeatherInput) -> float:
        pass


class StandardPricingStrategy(PricingStrategy):
    def calculate_final_cost(self, base_cost: float, weather_data: WeatherInput) -> float:
        return float(base_cost)


class ExtremeWeatherPricingStrategy(PricingStrategy):
    def calculate_final_cost(self, base_cost: float, weather_data: WeatherInput) -> float:
        windspeed = _extract_windspeed(weather_data)
        surcharge = EXTREME_WEATHER_SURCHARGE if windspeed > SEVERE_WIND_THRESHOLD else 0.0
        return float(base_cost) + surcharge


class FleetCapacityStrategy(ABC):
    @abstractmethod
    def calculate_effective_capacity(self, vehicle: Vehicle, weather_data: WeatherInput) -> float:
        pass


class StandardCapacityStrategy(FleetCapacityStrategy):
    def calculate_effective_capacity(self, vehicle: Vehicle, weather_data: WeatherInput) -> float:
        return float(vehicle.max_weight_capacity)


class WeatherAdjustedCapacityStrategy(FleetCapacityStrategy):
    def calculate_effective_capacity(self, vehicle: Vehicle, weather_data: WeatherInput) -> float:
        windspeed = _extract_windspeed(weather_data)
        if windspeed > SEVERE_WIND_THRESHOLD:
            return round(vehicle.max_weight_capacity * SEVERE_CAPACITY_FACTOR, 2)
        return float(vehicle.max_weight_capacity)


def classify_weather_risk(weather_data: WeatherInput) -> str:
    windspeed = _extract_windspeed(weather_data)
    if isinstance(weather_data, WeatherData):
        temperature = weather_data.temperature
    else:
        temperature = weather_data.get("temperature", 20.0)
    if windspeed > 35.0 or temperature >= 40.0 or temperature <= 0.0:
        return "HIGH"
    if windspeed > 20.0 or temperature >= 35.0 or temperature <= 5.0:
        return "MEDIUM"
    return "LOW"