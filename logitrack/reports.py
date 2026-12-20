from typing import Any, Dict, List

try:
    from .models import Driver, ShipmentOrder, Vehicle
except (ImportError, ValueError):
    from models import Driver, ShipmentOrder, Vehicle


def generate_integrated_fleet_report(
        vehicles: List[Vehicle],
        shipments: List[ShipmentOrder],
        weather_evaluations: List[Dict[str, Any]]
) -> Dict[str, Any]:
    total_vehicles = len(vehicles)
    if total_vehicles == 0:
        return {"status": "No vehicles available"}

    in_maintenance = sum(1 for v in vehicles if v.mechanical_status == "In Maintenance")
    active_vehicles = total_vehicles - in_maintenance

    standard_capacity = sum(v.max_weight_capacity for v in vehicles if v.mechanical_status == "OK")

    weather_affected_shipments = 0
    blocked_or_fallback_shipments = 0
    effective_capacity = standard_capacity

    for eval_data in weather_evaluations:
        windspeed = eval_data.get("windspeed")
        is_weather_affected = bool(eval_data.get("weather_affected", False)) or (
            isinstance(windspeed, (int, float)) and not isinstance(windspeed, bool) and windspeed > 35.0
        )
        if is_weather_affected:
            weather_affected_shipments += 1
        if eval_data.get("fallback_mode", False) or eval_data.get("dispatched") is False:
            blocked_or_fallback_shipments += 1

    if weather_affected_shipments > 0:
        effective_capacity = standard_capacity * 0.8

    utilized_weight = sum(
        s.total_weight for s in shipments
        if s.assigned_vehicle and s.assigned_vehicle.mechanical_status == "OK"
    )

    utilization_rate = (utilized_weight / effective_capacity * 100) if effective_capacity > 0 else 0

    recommendation = "Fleet utilization is balanced and optimal."
    if utilization_rate > 85:
        recommendation = "Warning: High fleet utilization. Consider expanding the fleet."
    elif in_maintenance / total_vehicles > 0.3:
        recommendation = "Warning: High maintenance rate. Review vehicle health."

    if weather_affected_shipments > 0:
        recommendation += " Note: Weather conditions are reducing fleet safety capacity."
    if blocked_or_fallback_shipments > 0:
        recommendation += (
            f" Action Required: {blocked_or_fallback_shipments} shipment(s) blocked or awaiting manual review."
        )

    return {
        "total_vehicles": total_vehicles,
        "active_vehicles": active_vehicles,
        "in_maintenance": in_maintenance,
        "standard_capacity_kg": standard_capacity,
        "effective_weather_adjusted_capacity_kg": round(effective_capacity, 2),
        "weather_affected_shipments_count": weather_affected_shipments,
        "blocked_or_fallback_shipments_count": blocked_or_fallback_shipments,
        "current_utilized_weight_kg": round(utilized_weight, 2),
        "utilization_percentage": round(utilization_rate, 2),
        "strategic_recommendation": recommendation,
    }


def detect_operational_anomalies(
        shipments: List[ShipmentOrder],
        valid_vehicles: List[Vehicle],
        valid_drivers: List[Driver],
) -> List[str]:
    anomalies = []
    valid_vehicle_plates = {v.license_plate for v in valid_vehicles}
    valid_driver_ids = {d.driver_id for d in valid_drivers}

    for shipment in shipments:
        vehicle = shipment.assigned_vehicle
        if vehicle:
            if vehicle.license_plate not in valid_vehicle_plates:
                anomalies.append(
                    f"Integrity Anomaly: Shipment {shipment.order_id} references unknown vehicle license plate '{vehicle.license_plate}'."
                )
            driver = vehicle.assigned_driver
            if driver and driver.driver_id not in valid_driver_ids:
                anomalies.append(
                    f"Integrity Anomaly: Vehicle {vehicle.license_plate} is driven by unregistered driver ID '{driver.driver_id}'."
                )
            if shipment.total_weight > vehicle.max_weight_capacity:
                anomalies.append(
                    f"Capacity Anomaly: Shipment {shipment.order_id} total weight ({shipment.total_weight:.2f}kg) exceeds vehicle capacity ({vehicle.max_weight_capacity:.2f}kg)."
                )
            if vehicle.mechanical_status != "OK":
                anomalies.append(
                    f"Maintenance Anomaly: Shipment {shipment.order_id} assigned to disabled vehicle {vehicle.license_plate} (Status: {vehicle.mechanical_status})."
                )

    return anomalies