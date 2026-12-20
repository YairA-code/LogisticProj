from unittest.mock import MagicMock, patch
import pytest

from logitrack.api_client import WeatherApiClient, WeatherData
from logitrack.observer import DelayStatisticsObserver, FleetSafetyObserver
from logitrack.services import WeatherShippingService
from logitrack.strategy import (
    ExtremeWeatherPricingStrategy,
    StandardCapacityStrategy,
    StandardPricingStrategy,
    WeatherAdjustedCapacityStrategy,
    classify_weather_risk,
)


@pytest.mark.parametrize(
    "windspeed, expected_cost",
    [
        (20.0, 100.0),
        (35.0, 100.0),
        (36.0, 150.0),
        (45.0, 150.0),
    ],
)
def test_extreme_weather_pricing_strategy_parametrize(windspeed, expected_cost):
    strategy = ExtremeWeatherPricingStrategy()
    assert strategy.calculate_final_cost(100.0, {"windspeed": windspeed}) == expected_cost


def test_standard_pricing_strategy_ignores_wind():
    strategy = StandardPricingStrategy()
    assert strategy.calculate_final_cost(100.0, {"windspeed": 50.0}) == 100.0


def test_standard_capacity_strategy_keeps_full_capacity(sample_vehicle):
    strategy = StandardCapacityStrategy()
    assert strategy.calculate_effective_capacity(sample_vehicle, {"windspeed": 50.0}) == 100.0


def test_weather_adjusted_capacity_normal_and_boundary(sample_vehicle):
    strategy = WeatherAdjustedCapacityStrategy()
    assert strategy.calculate_effective_capacity(sample_vehicle, {"windspeed": 20.0}) == 100.0
    assert strategy.calculate_effective_capacity(sample_vehicle, {"windspeed": 35.0}) == 100.0


def test_weather_adjusted_capacity_extreme(sample_vehicle):
    strategy = WeatherAdjustedCapacityStrategy()
    assert strategy.calculate_effective_capacity(sample_vehicle, {"windspeed": 40.0}) == 80.0


def test_strategy_rejects_non_numeric_windspeed(sample_vehicle):
    with pytest.raises(ValueError):
        ExtremeWeatherPricingStrategy().calculate_final_cost(100.0, {"windspeed": "forty"})
    with pytest.raises(ValueError):
        WeatherAdjustedCapacityStrategy().calculate_effective_capacity(sample_vehicle, {"windspeed": "forty"})


def test_single_event_dispatch_blocked_triggers_both_observers(sample_vehicle):
    safety_observer = FleetSafetyObserver()
    delay_observer = DelayStatisticsObserver()

    service = WeatherShippingService(api_client=MagicMock(spec=WeatherApiClient))
    service.attach_observer(safety_observer)
    service.attach_observer(delay_observer)

    with patch("logitrack.observer.logger.warning") as mock_warn:
        service.notify_observers("DISPATCH_BLOCKED", {"order_id": "O1", "vehicle": sample_vehicle})
        mock_warn.assert_called_once()

    assert len(safety_observer.safety_alerts) == 1
    assert safety_observer.safety_alerts[0]["event"] == "DISPATCH_BLOCKED"
    assert getattr(sample_vehicle, "requires_safety_check", False) is True
    assert delay_observer.delayed_shipments_count == 1
    assert "O1" in delay_observer.delayed_order_ids


def test_single_event_high_wind_triggers_both_observers(sample_vehicle):
    safety_observer = FleetSafetyObserver()
    delay_observer = DelayStatisticsObserver()

    service = WeatherShippingService(api_client=MagicMock(spec=WeatherApiClient))
    service.attach_observer(safety_observer)
    service.attach_observer(delay_observer)

    service.notify_observers(
        "HIGH_WIND_WARNING",
        {"order_id": "O2", "vehicle": sample_vehicle, "windspeed": 45.0},
    )

    assert len(safety_observer.safety_alerts) == 1
    assert safety_observer.safety_alerts[0]["event"] == "HIGH_WIND_WARNING"
    assert delay_observer.weather_warnings_count == 1


@pytest.mark.parametrize(
    "windspeed, temperature, expected_risk",
    [
        (10.0, 22.0, "LOW"),
        (25.0, 22.0, "MEDIUM"),
        (10.0, 36.0, "MEDIUM"),
        (40.0, 22.0, "HIGH"),
        (10.0, 42.0, "HIGH"),
        (10.0, -2.0, "HIGH"),
    ],
)
def test_classify_weather_risk_levels(windspeed, temperature, expected_risk):
    weather = WeatherData(temperature=temperature, windspeed=windspeed)
    assert classify_weather_risk(weather) == expected_risk


def test_classify_weather_risk_rejects_invalid_input():
    with pytest.raises(ValueError):
        classify_weather_risk({"windspeed": "forty", "temperature": 22.0})
    with pytest.raises(ValueError):
        classify_weather_risk({"windspeed": 10.0, "temperature": "hot"})