import logging
from typing import Any, Dict, List, Optional

try:
    from .api_client import WeatherApiClient, parse_weather_response
    from .models import ShipmentOrder, Vehicle
    from .observer import DispatchObserver
    from .strategy import (
        ExtremeWeatherPricingStrategy,
        FleetCapacityStrategy,
        PricingStrategy,
        SEVERE_CAPACITY_FACTOR,
        WeatherAdjustedCapacityStrategy,
        classify_weather_risk,
    )
except (ImportError, ValueError):
    from api_client import WeatherApiClient, parse_weather_response
    from models import ShipmentOrder, Vehicle
    from observer import DispatchObserver
    from strategy import (
        ExtremeWeatherPricingStrategy,
        FleetCapacityStrategy,
        PricingStrategy,
        SEVERE_CAPACITY_FACTOR,
        WeatherAdjustedCapacityStrategy,
        classify_weather_risk,
    )

logger = logging.getLogger("logitrack.services")


class WeatherShippingService:
    def __init__(
        self,
        api_client: Optional[WeatherApiClient] = None,
        capacity_strategy: Optional[FleetCapacityStrategy] = None,
        pricing_strategy: Optional[PricingStrategy] = None,
    ) -> None:
        self.api_client = api_client or WeatherApiClient()
        self.capacity_strategy = capacity_strategy or WeatherAdjustedCapacityStrategy()
        self.pricing_strategy = pricing_strategy or ExtremeWeatherPricingStrategy()
        self._observers: List[DispatchObserver] = []

    def attach_observer(self, observer: DispatchObserver) -> None:
        self._observers.append(observer)

    def notify_observers(self, event_type: str, data: Dict[str, Any]) -> None:
        for obs in self._observers:
            obs.update(event_type, data)

    def evaluate_shipment(
        self,
        shipment: ShipmentOrder,
        vehicle: Vehicle,
        latitude: float,
        longitude: float,
    ) -> Dict[str, Any]:
        try:
            raw_response = self.api_client.fetch_weather(latitude, longitude)
            weather = parse_weather_response(raw_response)
        except Exception as exc:
            logger.error(
                f"Weather evaluation failed for order {shipment.order_id} ({type(exc).__name__}): {exc}. "
                "Entering protective fallback mode (dispatch halted pending manual review)."
            )
            conservative_capacity = round(vehicle.max_weight_capacity * SEVERE_CAPACITY_FACTOR, 2)
            self.notify_observers(
                "WEATHER_SERVICE_FALLBACK",
                {
                    "order_id": shipment.order_id,
                    "vehicle": vehicle,
                    "reason": str(exc),
                },
            )
            return {
                "order_id": shipment.order_id,
                "final_cost": shipment.total_cost,
                "effective_capacity": conservative_capacity,
                "is_weight_safe": False,
                "dispatched": False,
                "requires_manual_review": True,
                "fallback_mode": True,
                "windspeed": None,
                "temperature": None,
                "weather_affected": False,
                "risk_level": "UNKNOWN",
            }

        effective_capacity = self.capacity_strategy.calculate_effective_capacity(vehicle, weather)
        final_cost = self.pricing_strategy.calculate_final_cost(shipment.total_cost, weather)
        risk_level = classify_weather_risk(weather)

        if weather.is_severe:
            self.notify_observers(
                "HIGH_WIND_WARNING",
                {
                    "order_id": shipment.order_id,
                    "vehicle": vehicle,
                    "windspeed": weather.windspeed,
                },
            )

        is_weight_safe = shipment.total_weight <= effective_capacity
        dispatched = False

        if is_weight_safe and vehicle.mechanical_status == "OK" and vehicle.assigned_driver is not None:
            shipment.dispatch(vehicle)
            dispatched = True
            logger.info(
                f"Order {shipment.order_id} dispatched on vehicle {vehicle.license_plate} "
                f"(windspeed={weather.windspeed} km/h, risk={risk_level}, effective_capacity={effective_capacity}kg)."
            )
        else:
            logger.warning(
                f"Dispatch blocked for order {shipment.order_id} on vehicle {vehicle.license_plate}: "
                f"weight={shipment.total_weight}kg, effective_capacity={effective_capacity}kg, "
                f"mechanical_status={vehicle.mechanical_status}, has_driver={vehicle.assigned_driver is not None}."
            )
            self.notify_observers(
                "DISPATCH_BLOCKED",
                {
                    "order_id": shipment.order_id,
                    "vehicle": vehicle,
                    "windspeed": weather.windspeed,
                    "shipment_weight": shipment.total_weight,
                    "effective_capacity": effective_capacity,
                },
            )

        return {
            "order_id": shipment.order_id,
            "final_cost": final_cost,
            "effective_capacity": effective_capacity,
            "is_weight_safe": is_weight_safe,
            "dispatched": dispatched,
            "requires_manual_review": False,
            "fallback_mode": False,
            "windspeed": weather.windspeed,
            "temperature": weather.temperature,
            "weather_affected": weather.is_severe,
            "risk_level": risk_level,
        }
