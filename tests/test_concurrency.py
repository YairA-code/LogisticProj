import asyncio
import threading

from logitrack.async_processing import run_async_fetch, run_sequential_fetch
from logitrack.models import ShipmentOrder, StandardParcel
from logitrack.threaded_processing import FleetResourceManager


def test_async_and_sequential_weather_fetch_identical_order_despite_different_completion():
    destinations = [
        {"city": "Tel Aviv", "lat": 32.08, "lon": 34.78, "delay": 0.12},
        {"city": "Haifa", "lat": 32.79, "lon": 34.98, "delay": 0.02},
        {"city": "Eilat", "lat": 29.55, "lon": 34.95, "delay": 0.06},
    ]

    seq_completion = []
    async_completion = []

    seq_results = asyncio.run(run_sequential_fetch(destinations, completion_log=seq_completion))
    async_results = asyncio.run(run_async_fetch(destinations, completion_log=async_completion))

    assert async_results == seq_results
    assert [r["destination"] for r in async_results] == ["Tel Aviv", "Haifa", "Eilat"]
    assert seq_completion == ["Tel Aviv", "Haifa", "Eilat"]
    assert async_completion == ["Haifa", "Eilat", "Tel Aviv"]


def test_fleet_resource_manager_lock_two_competing_threads():
    manager = FleetResourceManager(100.0)

    order1 = ShipmentOrder("O1")
    order1.add_parcel(StandardParcel("P1", 60.0, "Tel Aviv"))

    order2 = ShipmentOrder("O2")
    order2.add_parcel(StandardParcel("P2", 70.0, "Haifa"))

    t1 = threading.Thread(target=manager.assign_shipment, args=("Worker-1", order1))
    t2 = threading.Thread(target=manager.assign_shipment, args=("Worker-2", order2))

    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert manager.successful_assignments == 1
    assert manager.available_capacity in (30.0, 40.0)
    assert manager.available_capacity >= 0.0


def test_fleet_resource_manager_lock_five_competing_threads():
    manager = FleetResourceManager(100.0)
    threads = []

    for i in range(5):
        order = ShipmentOrder(f"ORD-{i}")
        order.add_parcel(StandardParcel(f"P-{i}", 30.0, "Tel Aviv"))
        threads.append(threading.Thread(target=manager.assign_shipment, args=(f"Worker-{i}", order)))

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert manager.successful_assignments == 3
    assert manager.available_capacity == 10.0