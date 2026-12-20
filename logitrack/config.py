import os
from dotenv import load_dotenv

load_dotenv()


def _get_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _get_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


WEATHER_API_URL: str = os.getenv("WEATHER_API_URL", "https://api.open-meteo.com/v1/forecast")
WEATHER_API_KEY: str = os.getenv("WEATHER_API_KEY", "")
REQUEST_TIMEOUT: float = _get_float_env("REQUEST_TIMEOUT", 5.0)
MAX_RETRIES: int = _get_int_env("MAX_RETRIES", 3)
RETRY_DELAY: float = _get_float_env("RETRY_DELAY", 1.0)