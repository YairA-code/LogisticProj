from unittest.mock import MagicMock

from logitrack.api_client import WeatherApiClient, WeatherData
from logitrack.models import Driver, ShipmentOrder, StandardParcel, Vehicle
from logitrack.observer import DelayStatisticsObserver, FleetSafetyObserver
from logitrack.services import WeatherShippingService
from logitrack.strategy import ExtremeWeatherPricingStrategy, WeatherAdjustedCapacityStrategy


def test_integrated_workflow_success_dispatches_and_updates_state(sample_order, sample_vehicle):
    driver = Driver("D1", "Alex Levi")
    sample_vehicle.assign_driver(driver)

    mock_api = MagicMock(spec=WeatherApiClient)
    mock_api.fetch_weather.return_value = WeatherData(temperature=23.0, windspeed=15.0, weathercode=1)

    safety_observer = FleetSafetyObserver()
    delay_observer = DelayStatisticsObserver()
    service = WeatherShippingService(
        api_client=mock_api,
        capacity_strategy=WeatherAdjustedCapacityStrategy(),
        pricing_strategy=ExtremeWeatherPricingStrategy(),
    )
    service.attach_observer(safety_observer)
    service.attach_observer(delay_observer)

    result = service.evaluate_shipment(sample_order, sample_vehicle, 32.08, 34.78)

    assert result["dispatched"] is True
    assert result["is_weight_safe"] is True
    assert result["fallback_mode"] is False
    assert result["final_cost"] == 150.0
    assert result["effective_capacity"] == 100.0
    assert result["windspeed"] == 15.0
    assert sample_order.assigned_vehicle is sample_vehicle
    assert sample_order.parcels[0].status == "In Transit"
    assert len(safety_observer.safety_alerts) == 0
    assert delay_observer.delayed_shipments_count == 0


def test_integrated_workflow_severe_weather_blocks_dispatch_and_notifies_both_observers(sample_vehicle):
    driver = Driver("D1", "Alex Levi")
    sample_vehicle.assign_driver(driver)

    heavy_order = ShipmentOrder("O-HEAVY")
    heavy_order.add_parcel(StandardParcel("P1", 85.0, "Haifa"))

    mock_api = MagicMock(spec=WeatherApiClient)
    mock_api.fetch_weather.return_value = WeatherData(temperature=18.0, windspeed=42.0, weathercode=75)

    safety_observer = FleetSafetyObserver()
    delay_observer = DelayStatisticsObserver()
    service = WeatherShippingService(
        api_client=mock_api,
        capacity_strategy=WeatherAdjustedCapacityStrategy(),
        pricing_strategy=ExtremeWeatherPricingStrategy(),
    )
    service.attach_observer(safety_observer)
    service.attach_observer(delay_observer)

    result = service.evaluate_shipment(heavy_order, sample_vehicle, 32.79, 34.98)

    assert result["dispatched"] is False
    assert result["is_weight_safe"] is False
    assert result["effective_capacity"] == 80.0
    assert result["final_cost"] == 1325.0
    assert result["weather_affected"] is True
    assert heavy_order.assigned_vehicle is None
    assert heavy_order.parcels[0].status == "Pending"
    assert getattr(sample_vehicle, "requires_safety_check", False) is True
    assert len(safety_observer.safety_alerts) == 2
    assert delay_observer.weather_warnings_count == 1
    assert delay_observer.delayed_shipments_count == 1


def test_integrated_workflow_api_failure_protective_fallback(sample_order, sample_vehicle):
    driver = Driver("D1", "Alex Levi")
    sample_vehicle.assign_driver(driver)

    mock_api = MagicMock(spec=WeatherApiClient)
    mock_api.fetch_weather.side_effect = ConnectionError("API Down")

    safety_observer = FleetSafetyObserver()
    delay_observer = DelayStatisticsObserver()
    service = WeatherShippingService(api_client=mock_api)
    service.attach_observer(safety_observer)
    service.attach_observer(delay_observer)

    result = service.evaluate_shipment(sample_order, sample_vehicle, 32.0, 34.0)

    assert result["fallback_mode"] is True
    assert result["dispatched"] is False
    assert result["is_weight_safe"] is False
    assert result["requires_manual_review"] is True
    assert result["effective_capacity"] == 80.0
    assert sample_order.assigned_vehicle is None
    assert sample_order.parcels[0].status == "Pending"
    assert getattr(sample_vehicle, "requires_safety_check", False) is True
    assert len(safety_observer.safety_alerts) == 1
    assert delay_observer.delayed_shipments_count == 1


def test_integrated_workflow_invalid_windspeed_string_handled_gracefully(sample_order, sample_vehicle):
    driver = Driver("D1", "Alex Levi")
    sample_vehicle.assign_driver(driver)

    mock_api = MagicMock(spec=WeatherApiClient)
    mock_api.fetch_weather.return_value = {"current_weather": {"windspeed": "forty", "temperature": 22.0}}

    service = WeatherShippingService(api_client=mock_api)
    result = service.evaluate_shipment(sample_order, sample_vehicle, 32.0, 34.0)

    assert result["fallback_mode"] is True
    assert result["dispatched"] is False
    assert result["requires_manual_review"] is True
    assert sample_order.assigned_vehicle is None
    assert sample_order.parcels[0].status == "Pending"
