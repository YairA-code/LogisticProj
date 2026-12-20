from unittest.mock import MagicMock

from logitrack.api_client import WeatherApiClient, WeatherData
from logitrack.models import Driver, ShipmentOrder, StandardParcel, Vehicle
from logitrack.reports import detect_operational_anomalies, generate_integrated_fleet_report
from logitrack.services import WeatherShippingService


def test_integrated_fleet_report_generation_from_service_evaluations():
    v1 = Vehicle("11-222-33", 100.0, "OK")
    v2 = Vehicle("44-555-66", 100.0, "In Maintenance")
    d1 = Driver("D1", "Alex Levi")
    v1.assign_driver(d1)

    order_calm = ShipmentOrder("O-CALM")
    order_calm.add_parcel(StandardParcel("P1", 50.0, "Tel Aviv"))

    order_storm = ShipmentOrder("O-STORM")
    order_storm.add_parcel(StandardParcel("P2", 85.0, "Haifa"))

    mock_api = MagicMock(spec=WeatherApiClient)
    mock_api.fetch_weather.side_effect = [
        WeatherData(temperature=24.0, windspeed=15.0, weathercode=1),
        WeatherData(temperature=17.0, windspeed=42.0, weathercode=75),
    ]
    service = WeatherShippingService(api_client=mock_api)

    eval_calm = service.evaluate_shipment(order_calm, v1, 32.08, 34.78)
    eval_storm = service.evaluate_shipment(order_storm, v1, 32.79, 34.98)

    report = generate_integrated_fleet_report([v1, v2], [order_calm, order_storm], [eval_calm, eval_storm])

    assert report["total_vehicles"] == 2
    assert report["active_vehicles"] == 1
    assert report["in_maintenance"] == 1
    assert report["standard_capacity_kg"] == 100.0
    assert report["effective_weather_adjusted_capacity_kg"] == 80.0
    assert report["weather_affected_shipments_count"] == 1
    assert report["blocked_or_fallback_shipments_count"] == 1
    assert report["current_utilized_weight_kg"] == 50.0
    assert report["utilization_percentage"] == 62.5
    assert "Weather conditions are reducing fleet safety capacity." in report["strategic_recommendation"]


def test_detect_operational_anomalies_invalid_cross_subsystem_relationships():
    registered_vehicle = Vehicle("11-222-33", 100.0, "OK")
    registered_driver = Driver("D1", "Alex Levi")

    unknown_vehicle = Vehicle("99-999-99", 100.0, "OK")
    unregistered_driver = Driver("D-UNKNOWN", "Ghost Driver")
    unknown_vehicle.assign_driver(unregistered_driver)

    shipment = ShipmentOrder("O-BAD")
    shipment.add_parcel(StandardParcel("P1", 20.0, "Haifa"))
    shipment.dispatch(unknown_vehicle)

    anomalies = detect_operational_anomalies(
        shipments=[shipment],
        valid_vehicles=[registered_vehicle],
        valid_drivers=[registered_driver],
    )

    assert len(anomalies) == 2
    assert any("unknown vehicle license plate '99-999-99'" in a for a in anomalies)
    assert any("unregistered driver ID 'D-UNKNOWN'" in a for a in anomalies)