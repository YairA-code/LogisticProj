import argparse
import asyncio
import json
import logging
from pathlib import Path
import sys
from typing import Any, Dict, List
from unittest.mock import MagicMock

_current_dir = Path(__file__).resolve().parent
if str(_current_dir) not in sys.path:
    sys.path.insert(0, str(_current_dir))

from logitrack.api_client import WeatherApiClient, WeatherData
from logitrack.async_processing import verify_async_versions
from logitrack.models import Driver, ShipmentOrder, StandardParcel, Vehicle
from logitrack.observer import DelayStatisticsObserver, FleetSafetyObserver
from logitrack.reports import detect_operational_anomalies, generate_integrated_fleet_report
from logitrack.repository import VehicleRepository
from logitrack.services import WeatherShippingService
from logitrack.strategy import (
    ExtremeWeatherPricingStrategy,
    StandardCapacityStrategy,
    StandardPricingStrategy,
    WeatherAdjustedCapacityStrategy,
)
from logitrack.threaded_processing import run_threaded_simulation


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s | %(name)s | %(message)s",
    )


def print_header(title: str) -> None:
    print(f"\n{'=' * 20} {title} {'=' * 20}")


def load_demo_data() -> Dict[str, Any]:
    data_path = _current_dir / "data" / "demo_data.json"
    with open(data_path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_demo_order_and_vehicle(data: Dict[str, Any], order_suffix: str = "") -> tuple[ShipmentOrder, Vehicle, Driver]:
    vehicle = Vehicle(data["vehicle_plate"], data["vehicle_capacity"], "OK")
    driver = Driver(data["driver_id"], data["driver_name"])
    vehicle.assign_driver(driver)

    order = ShipmentOrder(f"{data['order_id']}{order_suffix}")
    for p in data["parcels"]:
        order.add_parcel(StandardParcel(p["id"], p["weight"], p["destination"]))

    return order, vehicle, driver


def print_evaluation(label: str, source_tag: str, result: Dict[str, Any], order: ShipmentOrder) -> None:
    print(f"\n--- {label} [{source_tag}] ---")
    for key, value in result.items():
        print(f"  {key}: {value}")
    parcel_statuses = [f"{p.parcel_id}:{p.status}" for p in order.parcels]
    assigned_plate = order.assigned_vehicle.license_plate if order.assigned_vehicle else "None"
    print(f"  assigned_vehicle: {assigned_plate} | parcels: {', '.join(parcel_statuses)}")


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LogiTrack Stage 2 Demonstration")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Also run an explicit live HTTP request against the real Open-Meteo API.",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> None:
    args = parse_args(argv)
    configure_logging()

    print_header("LogiTrack Logistics System - Stage 2 Demonstration")
    print("Default run is OFFLINE (simulated/mocked data, no network or API key required).")
    if not args.live:
        print("Tip: run 'python main.py --live' to also execute a real Open-Meteo API call.")

    demo_data = load_demo_data()

    print_header("1. Asynchronous vs. Sequential Weather Fetching (SIMULATED)")
    async_summary = asyncio.run(verify_async_versions())
    print(f"  Input order:                 {[r['destination'] for r in async_summary['sequential_results']]}")
    print(f"  Async completion order:      {async_summary['async_completion_order']}")
    print(f"  Async result order:          {[r['destination'] for r in async_summary['async_results']]}")
    print(f"  Identical & order preserved: {async_summary['identical_and_ordered']}")
    print(
        f"  Elapsed time:                sequential={async_summary['sequential_elapsed_sec']}s "
        f"vs async={async_summary['async_elapsed_sec']}s"
    )

    print_header("2. Thread-Safe Fleet Capacity Management (Lock)")
    manager = run_threaded_simulation()
    print(f"  Successful assignments: {manager.successful_assignments}")
    print(f"  Remaining capacity:     {manager.available_capacity} kg")

    print_header("3. Design Patterns & Integrated Cross-Subsystem Workflow (SIMULATED)")
    evaluations: List[Dict[str, Any]] = []
    shipments: List[ShipmentOrder] = []

    safety_observer = FleetSafetyObserver()
    delay_observer = DelayStatisticsObserver()

    calm_api = MagicMock(spec=WeatherApiClient)
    calm_api.fetch_weather.return_value = WeatherData(temperature=24.0, windspeed=15.0, weathercode=1)
    calm_service = WeatherShippingService(
        api_client=calm_api,
        capacity_strategy=StandardCapacityStrategy(),
        pricing_strategy=StandardPricingStrategy(),
    )
    calm_service.attach_observer(safety_observer)
    calm_service.attach_observer(delay_observer)

    calm_order, calm_vehicle, calm_driver = build_demo_order_and_vehicle(demo_data, order_suffix="-CALM")
    calm_result = calm_service.evaluate_shipment(
        calm_order, calm_vehicle, demo_data["dest_lat"], demo_data["dest_lon"]
    )
    evaluations.append(calm_result)
    shipments.append(calm_order)
    print_evaluation("Scenario A: Calm Weather + Standard Strategies", "SIMULATED / OFFLINE", calm_result, calm_order)

    storm_api = MagicMock(spec=WeatherApiClient)
    storm_api.fetch_weather.return_value = WeatherData(temperature=18.0, windspeed=42.0, weathercode=75)
    storm_service = WeatherShippingService(
        api_client=storm_api,
        capacity_strategy=WeatherAdjustedCapacityStrategy(),
        pricing_strategy=ExtremeWeatherPricingStrategy(),
    )
    storm_service.attach_observer(safety_observer)
    storm_service.attach_observer(delay_observer)

    storm_order, storm_vehicle, storm_driver = build_demo_order_and_vehicle(demo_data, order_suffix="-STORM")
    storm_result = storm_service.evaluate_shipment(
        storm_order, storm_vehicle, demo_data["dest_lat"], demo_data["dest_lon"]
    )
    evaluations.append(storm_result)
    shipments.append(storm_order)
    print_evaluation(
        "Scenario B: Severe Wind (42 km/h) + Weather-Adjusted Strategies",
        "SIMULATED / OFFLINE",
        storm_result,
        storm_order,
    )

    failing_api = MagicMock(spec=WeatherApiClient)
    failing_api.fetch_weather.side_effect = ConnectionError("Weather API unavailable after retries")
    fallback_service = WeatherShippingService(
        api_client=failing_api,
        capacity_strategy=WeatherAdjustedCapacityStrategy(),
        pricing_strategy=ExtremeWeatherPricingStrategy(),
    )
    fallback_service.attach_observer(safety_observer)
    fallback_service.attach_observer(delay_observer)

    fallback_order, fallback_vehicle, _ = build_demo_order_and_vehicle(demo_data, order_suffix="-FALLBACK")
    fallback_result = fallback_service.evaluate_shipment(
        fallback_order, fallback_vehicle, demo_data["dest_lat"], demo_data["dest_lon"]
    )
    evaluations.append(fallback_result)
    shipments.append(fallback_order)
    print_evaluation(
        "Scenario C: External Service Failure -> Protective Fallback",
        "SIMULATED / OFFLINE",
        fallback_result,
        fallback_order,
    )

    print("\n--- Observer Summary (Single Events Triggering Both Observers) ---")
    print(f"  FleetSafetyObserver alerts recorded:   {len(safety_observer.safety_alerts)}")
    print(f"  DelayStatisticsObserver delayed count: {delay_observer.delayed_shipments_count}")
    print(f"  DelayStatisticsObserver wind warnings: {delay_observer.weather_warnings_count}")
    print(f"  Storm vehicle requires safety check:   {getattr(storm_vehicle, 'requires_safety_check', False)}")

    print_header("4. Integrated Business Fleet Report & Anomaly Check")
    fleet_repo = VehicleRepository(_current_dir / "data" / "vehicles_data.jsonl")
    fleet_vehicles = list(fleet_repo.load_vehicles())

    report = generate_integrated_fleet_report(fleet_vehicles, shipments, evaluations)
    for key, value in report.items():
        print(f"  {key}: {value}")

    anomalies = detect_operational_anomalies(shipments, fleet_vehicles, [calm_driver, storm_driver])
    print(f"  Operational anomalies detected: {len(anomalies)}")

    if args.live:
        print_header("5. Real External Service Connection (LIVE NETWORK)")
        real_service = WeatherShippingService(
            api_client=WeatherApiClient(),
            capacity_strategy=WeatherAdjustedCapacityStrategy(),
            pricing_strategy=ExtremeWeatherPricingStrategy(),
        )
        real_service.attach_observer(FleetSafetyObserver())
        real_service.attach_observer(DelayStatisticsObserver())

        live_order, live_vehicle, _ = build_demo_order_and_vehicle(demo_data, order_suffix="-LIVE")
        live_result = real_service.evaluate_shipment(
            live_order, live_vehicle, demo_data["dest_lat"], demo_data["dest_lon"]
        )
        print_evaluation(
            "Live Open-Meteo Weather Evaluation",
            "REAL API (LIVE NETWORK)",
            live_result,
            live_order,
        )


if __name__ == "__main__":
    main()