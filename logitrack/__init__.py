from pathlib import Path
import sys

_pkg_dir = Path(__file__).resolve().parent
if str(_pkg_dir) not in sys.path:
    sys.path.insert(0, str(_pkg_dir))

from .api_client import WeatherApiClient, WeatherData, parse_weather_response
from .async_processing import run_async_fetch, run_sequential_fetch, verify_async_versions
from .context_managers import FleetDispatchSession
from .iterators import (
    ParcelCollection,
    ParcelIterator,
    build_available_fleet_pipeline,
    build_urgent_parcels_pipeline,
    filter_active_vehicles,
    filter_pending_parcels,
)
from .models import (
    Driver,
    ExpressParcel,
    Parcel,
    ShipmentOrder,
    StandardParcel,
    Vehicle,
)
from .observer import DelayStatisticsObserver, DispatchObserver, FleetSafetyObserver
from .processing import (
    DeliveryWaitlistQueue,
    PriorityDispatchQueue,
    ShipmentManagerDict,
    manage_destinations,
    process_incoming_batch,
    run_comprehensions,
    sort_parcels_collection,
    validate_fleet_data_relationships,
)
from .reports import (
    detect_operational_anomalies,
    generate_integrated_fleet_report,
)
from .repository import ParcelRepository, VehicleRepository
from .services import WeatherShippingService
from .strategy import (
    ExtremeWeatherPricingStrategy,
    FleetCapacityStrategy,
    PricingStrategy,
    StandardCapacityStrategy,
    StandardPricingStrategy,
    WeatherAdjustedCapacityStrategy,
    classify_weather_risk,
)
from .threaded_processing import FleetResourceManager, run_threaded_simulation

__all__ = [
    "Driver",
    "Vehicle",
    "Parcel",
    "StandardParcel",
    "ExpressParcel",
    "ShipmentOrder",
    "ParcelRepository",
    "VehicleRepository",
    "process_incoming_batch",
    "manage_destinations",
    "ShipmentManagerDict",
    "DeliveryWaitlistQueue",
    "PriorityDispatchQueue",
    "run_comprehensions",
    "sort_parcels_collection",
    "validate_fleet_data_relationships",
    "generate_integrated_fleet_report",
    "detect_operational_anomalies",
    "ParcelIterator",
    "ParcelCollection",
    "filter_active_vehicles",
    "filter_pending_parcels",
    "build_available_fleet_pipeline",
    "build_urgent_parcels_pipeline",
    "FleetDispatchSession",
    "WeatherApiClient",
    "WeatherData",
    "parse_weather_response",
    "WeatherShippingService",
    "PricingStrategy",
    "StandardPricingStrategy",
    "ExtremeWeatherPricingStrategy",
    "FleetCapacityStrategy",
    "StandardCapacityStrategy",
    "WeatherAdjustedCapacityStrategy",
    "classify_weather_risk",
    "DispatchObserver",
    "FleetSafetyObserver",
    "DelayStatisticsObserver",
    "run_sequential_fetch",
    "run_async_fetch",
    "verify_async_versions",
    "FleetResourceManager",
    "run_threaded_simulation",
]