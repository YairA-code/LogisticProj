from abc import ABC, abstractmethod
import logging
from typing import Any, Dict, List

logger = logging.getLogger("logitrack.observers")


class DispatchObserver(ABC):
    @abstractmethod
    def update(self, event_type: str, data: Dict[str, Any]) -> None:
        pass


class FleetSafetyObserver(DispatchObserver):
    def __init__(self) -> None:
        self.safety_alerts: List[Dict[str, Any]] = []

    def update(self, event_type: str, data: Dict[str, Any]) -> None:
        vehicle = data.get("vehicle")
        plate = vehicle.license_plate if vehicle else "UNKNOWN"

        if event_type == "HIGH_WIND_WARNING":
            windspeed = data.get("windspeed")
            self.safety_alerts.append({"event": event_type, "vehicle": plate, "windspeed": windspeed})
            logger.warning(
                f"[Safety Alert] Vehicle {plate} is facing {windspeed} km/h winds. "
                "Driver notified to reduce speed."
            )
        elif event_type == "DISPATCH_BLOCKED":
            order_id = data.get("order_id")
            if vehicle is not None:
                vehicle.requires_safety_check = True
            self.safety_alerts.append({"event": event_type, "vehicle": plate, "order_id": order_id})
            logger.warning(
                f"[Safety Alert] Dispatch blocked for order {order_id} on vehicle {plate}. "
                "Fleet safety review flagged."
            )
        elif event_type == "WEATHER_SERVICE_FALLBACK":
            order_id = data.get("order_id")
            if vehicle is not None:
                vehicle.requires_safety_check = True
            self.safety_alerts.append({"event": event_type, "vehicle": plate, "order_id": order_id})
            logger.warning(
                f"[Safety Alert] Weather service unavailable for order {order_id} on vehicle {plate}. "
                "Automatic dispatch halted pending manual clearance."
            )


class DelayStatisticsObserver(DispatchObserver):
    def __init__(self) -> None:
        self.delayed_shipments_count: int = 0
        self.weather_warnings_count: int = 0
        self.delayed_order_ids: List[str] = []

    def update(self, event_type: str, data: Dict[str, Any]) -> None:
        order_id = data.get("order_id", "UNKNOWN")

        if event_type == "HIGH_WIND_WARNING":
            self.weather_warnings_count += 1
            logger.info(
                f"[Analytics] High-wind warning logged for order {order_id}. "
                f"Total weather warnings today: {self.weather_warnings_count}"
            )
        elif event_type in ("DISPATCH_BLOCKED", "WEATHER_SERVICE_FALLBACK"):
            self.delayed_shipments_count += 1
            self.delayed_order_ids.append(order_id)
            logger.info(
                f"[Analytics] Shipment {order_id} delayed ({event_type}). "
                f"Total delayed today: {self.delayed_shipments_count}"
            )