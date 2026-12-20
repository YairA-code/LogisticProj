import json
import pytest
from logitrack.context_managers import FleetDispatchSession
from logitrack.models import Driver, ExpressParcel, StandardParcel, Vehicle
from logitrack.repository import ParcelRepository, VehicleRepository


def test_parcel_repository_reads_jsonl_with_tmp_path(tmp_path):
    data_file = tmp_path / "parcels.jsonl"
    records = [
        {"id": "P201", "type": "standard", "weight": 4.0, "destination": "Tel Aviv", "status": "Pending"},
        {"id": "P202", "type": "express", "weight": 2.0, "destination": "Haifa", "status": "Pending"},
    ]
    data_file.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")

    repo = ParcelRepository(data_file)
    parcels = repo.get_all()

    assert len(parcels) == 2
    assert isinstance(parcels[0], StandardParcel)
    assert isinstance(parcels[1], ExpressParcel)
    assert repo.find_by_id("P202").destination == "Haifa"
    assert repo.find_by_id("P999") is None


def test_parcel_repository_rejects_duplicate_ids_with_tmp_path(tmp_path):
    data_file = tmp_path / "dup_parcels.jsonl"
    records = [
        {"id": "P201", "type": "standard", "weight": 4.0, "destination": "Tel Aviv"},
        {"id": "P201", "type": "express", "weight": 2.0, "destination": "Haifa"},
    ]
    data_file.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")

    repo = ParcelRepository(data_file)
    with pytest.raises(ValueError, match="Duplicate parcel_id"):
        repo.get_all()


def test_vehicle_repository_reads_jsonl_with_tmp_path(tmp_path):
    vehicle_file = tmp_path / "vehicles.jsonl"
    vehicle_file.write_text(
        json.dumps({"license_plate": "11-222-33", "max_weight_capacity": 120.0, "mechanical_status": "OK"}) + "\n",
        encoding="utf-8",
    )

    repo = VehicleRepository(vehicle_file)
    vehicles = list(repo.load_vehicles())

    assert len(vehicles) == 1
    assert vehicles[0].license_plate == "11-222-33"
    assert vehicles[0].max_weight_capacity == 120.0


def test_standard_parcel_cost():
    parcel = StandardParcel("P1", 10.0, "Tel Aviv")
    assert parcel.calculate_cost() == 150.0


def test_express_parcel_cost():
    parcel = ExpressParcel("P2", 10.0, "Haifa")
    assert parcel.calculate_cost() == 200.0


def test_vehicle_capacity_validation():
    with pytest.raises(ValueError):
        Vehicle("11-222-33", -50.0, "OK")


def test_driver_availability_toggle():
    driver = Driver("D1", "Alex Levi")
    assert driver.is_available is True
    driver.set_availability(False)
    assert driver.is_available is False


def test_shipment_order_weight(sample_order):
    sample_order.add_parcel(ExpressParcel("P2", 2.5, "Haifa"))
    assert sample_order.total_weight == 12.5


def test_shipment_order_dispatch_success(sample_order, sample_vehicle):
    driver = Driver("D1", "Alex Levi")
    sample_vehicle.assign_driver(driver)
    sample_order.dispatch(sample_vehicle)
    assert sample_order.assigned_vehicle == sample_vehicle
    assert sample_order.parcels[0].status == "In Transit"


def test_shipment_order_dispatch_fail_maintenance(sample_order):
    vehicle = Vehicle("11-222-33", 100.0, "In Maintenance")
    with pytest.raises(ValueError):
        sample_order.dispatch(vehicle)


def test_shipment_order_dispatch_fail_capacity(sample_order, sample_vehicle):
    sample_order.add_parcel(StandardParcel("P3", 150.0, "Tel Aviv"))
    driver = Driver("D1", "Alex Levi")
    sample_vehicle.assign_driver(driver)
    with pytest.raises(ValueError):
        sample_order.dispatch(sample_vehicle)


def test_fleet_dispatch_session_rollback_on_error(sample_vehicle):
    driver = Driver("D1", "Alex Levi")
    with pytest.raises(RuntimeError):
        with FleetDispatchSession(sample_vehicle, driver) as assigned_vehicle:
            assert assigned_vehicle.assigned_driver is driver
            assert driver.is_available is False
            raise RuntimeError("Simulated dispatch failure")

    assert sample_vehicle.assigned_driver is None
    assert driver.is_available is True