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
MODERATE_WIND_THRESHOLD = 20.0
HIGH_RISK_TEMP_MAX = 40.0
HIGH_RISK_TEMP_MIN = 0.0
MEDIUM_RISK_TEMP_MAX = 35.0
MEDIUM_RISK_TEMP_MIN = 5.0
EXTREME_WEATHER_SURCHARGE = 50.0
SEVERE_CAPACITY_FACTOR = 0.8

WeatherInput = Union[WeatherData, Dict[str, Any]]


def _extract_numeric_field(weather_data: WeatherInput, field_name: str, allow_negative: bool = True) -> float:
    if isinstance(weather_data, WeatherData):
        raw_value: Any = getattr(weather_data, field_name)
    elif isinstance(weather_data, dict):
        if field_name not in weather_data:
            raise ValueError(f"Missing required field '{field_name}' in weather_data.")
        raw_value = weather_data[field_name]
    else:
        raise ValueError(f"Unsupported weather_data type: {type(weather_data).__name__}.")

    if (
        isinstance(raw_value, bool)
        or not isinstance(raw_value, (int, float))
        or not math.isfinite(raw_value)
        or (not allow_negative and raw_value < 0)
    ):
        raise ValueError(f"Invalid {field_name} value: {raw_value!r}")

    return float(raw_value)


def _extract_windspeed(weather_data: WeatherInput) -> float:
    return _extract_numeric_field(weather_data, "windspeed", allow_negative=False)


def _extract_temperature(weather_data: WeatherInput) -> float:
    return _extract_numeric_field(weather_data, "temperature", allow_negative=True)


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
    temperature = _extract_temperature(weather_data)

    if (
        windspeed > SEVERE_WIND_THRESHOLD
        or temperature >= HIGH_RISK_TEMP_MAX
        or temperature <= HIGH_RISK_TEMP_MIN
    ):
        return "HIGH"

    if (
        windspeed > MODERATE_WIND_THRESHOLD
        or temperature >= MEDIUM_RISK_TEMP_MAX
        or temperature <= MEDIUM_RISK_TEMP_MIN
    ):
        return "MEDIUM"

    return "LOW"