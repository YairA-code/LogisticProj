import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("logitrack.async_processing")

DEFAULT_CITY_DELAYS: Dict[str, float] = {
    "Tel Aviv": 0.30,
    "Haifa": 0.10,
    "Eilat": 0.20,
}


async def fetch_weather_simulated(
    destination: str,
    latitude: float,
    longitude: float,
    delay: Optional[float] = None,
    completion_log: Optional[List[str]] = None,
) -> Dict[str, Any]:
    simulated_delay = delay if delay is not None else DEFAULT_CITY_DELAYS.get(destination, 0.15)
    logger.info(f"Start fetching simulated weather for {destination} (delay={simulated_delay:.2f}s)")

    await asyncio.sleep(simulated_delay)

    windspeed = 40.0 if destination == "Haifa" else 15.0

    if completion_log is not None:
        completion_log.append(destination)

    logger.info(f"Finished fetching simulated weather for {destination}")

    return {
        "destination": destination,
        "latitude": latitude,
        "longitude": longitude,
        "windspeed": windspeed,
        "temperature": 22.0,
    }


async def run_sequential_fetch(
    destinations: List[Dict[str, Any]],
    completion_log: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    start_time = time.perf_counter()
    results: List[Dict[str, Any]] = []

    for item in destinations:
        result = await fetch_weather_simulated(
            item["city"],
            item["lat"],
            item["lon"],
            delay=item.get("delay"),
            completion_log=completion_log,
        )
        results.append(result)

    elapsed = time.perf_counter() - start_time
    logger.info(f"Sequential fetch completed in {elapsed:.2f} seconds")
    return results


async def run_async_fetch(
    destinations: List[Dict[str, Any]],
    completion_log: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    start_time = time.perf_counter()

    tasks = [
        asyncio.create_task(
            fetch_weather_simulated(
                item["city"],
                item["lat"],
                item["lon"],
                delay=item.get("delay"),
                completion_log=completion_log,
            )
        )
        for item in destinations
    ]

    results = list(await asyncio.gather(*tasks))

    elapsed = time.perf_counter() - start_time
    logger.info(f"Async fetch completed in {elapsed:.2f} seconds")
    return results


async def verify_async_versions(destinations: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    targets = destinations or [
        {"city": "Tel Aviv", "lat": 32.08, "lon": 34.78, "delay": 0.30},
        {"city": "Haifa", "lat": 32.79, "lon": 34.98, "delay": 0.10},
        {"city": "Eilat", "lat": 29.55, "lon": 34.95, "delay": 0.20},
    ]

    seq_completion: List[str] = []
    async_completion: List[str] = []

    seq_start = time.perf_counter()
    seq_results = await run_sequential_fetch(targets, completion_log=seq_completion)
    seq_elapsed = time.perf_counter() - seq_start

    async_start = time.perf_counter()
    async_results = await run_async_fetch(targets, completion_log=async_completion)
    async_elapsed = time.perf_counter() - async_start

    is_identical = seq_results == async_results
    logger.info(
        f"Sequential vs Async identical & ordered: {is_identical} | "
        f"Async completion order: {async_completion} | "
        f"Times: seq={seq_elapsed:.2f}s vs async={async_elapsed:.2f}s"
    )
    return {
        "sequential_results": seq_results,
        "async_results": async_results,
        "identical_and_ordered": is_identical,
        "sequential_completion_order": seq_completion,
        "async_completion_order": async_completion,
        "sequential_elapsed_sec": round(seq_elapsed, 3),
        "async_elapsed_sec": round(async_elapsed, 3),
    }
