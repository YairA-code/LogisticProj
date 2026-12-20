from unittest.mock import MagicMock, patch
import pytest
import requests

from logitrack.api_client import WeatherApiClient, WeatherData


@patch("logitrack.api_client.requests.get")
def test_weather_api_client_success(mock_get):
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "current_weather": {"windspeed": 20.0, "temperature": 25.0, "weathercode": 1}
    }
    mock_get.return_value = mock_response

    client = WeatherApiClient()
    result = client.fetch_weather(32.0, 34.0)

    assert isinstance(result, WeatherData)
    assert result.windspeed == 20.0
    assert result.temperature == 25.0
    assert result.weathercode == 1
    mock_response.raise_for_status.assert_called_once()


@patch("logitrack.api_client.time.sleep", return_value=None)
@patch("logitrack.api_client.requests.get")
def test_weather_api_client_timeout_retry_exhausted(mock_get, mock_sleep):
    mock_get.side_effect = requests.Timeout("Timeout")
    client = WeatherApiClient(timeout=0.1, max_retries=3, retry_delay=0.1)

    with pytest.raises(ConnectionError):
        client.fetch_weather(32.0, 34.0)

    assert mock_get.call_count == 3
    assert mock_sleep.call_count == 2


@patch("logitrack.api_client.time.sleep", return_value=None)
@patch("logitrack.api_client.requests.get")
def test_weather_api_client_retry_succeeds_after_temporary_failure(mock_get, mock_sleep):
    ok_response = MagicMock()
    ok_response.json.return_value = {"current_weather": {"windspeed": 18.5, "temperature": 24.0}}
    mock_get.side_effect = [requests.ConnectionError("Transient network drop"), ok_response]

    client = WeatherApiClient(timeout=0.5, max_retries=3, retry_delay=0.1)
    result = client.fetch_weather(32.08, 34.78)

    assert result == WeatherData(temperature=24.0, windspeed=18.5, weathercode=0)
    assert mock_get.call_count == 2
    assert mock_sleep.call_count == 1


@patch("logitrack.api_client.time.sleep", return_value=None)
@patch("logitrack.api_client.requests.get")
def test_weather_api_client_http_error_no_retry(mock_get, mock_sleep):
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("401 Unauthorized")
    mock_get.return_value = mock_response

    client = WeatherApiClient(max_retries=3)
    with pytest.raises(requests.exceptions.HTTPError):
        client.fetch_weather(32.0, 34.0)

    assert mock_get.call_count == 1
    assert mock_sleep.call_count == 0


@patch("logitrack.api_client.requests.get")
def test_weather_api_client_invalid_json_no_retry(mock_get):
    mock_response = MagicMock()
    mock_response.json.side_effect = ValueError("Malformed JSON")
    mock_get.return_value = mock_response

    client = WeatherApiClient(max_retries=3)
    with pytest.raises(ValueError, match="Malformed JSON"):
        client.fetch_weather(32.0, 34.0)

    assert mock_get.call_count == 1


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"current_weather": {"temperature": 22.0}},
        {"current_weather": {"windspeed": 15.0}},
        {"current_weather": {"windspeed": "forty", "temperature": 22.0}},
        {"current_weather": {"windspeed": -5.0, "temperature": 22.0}},
    ],
)
@patch("logitrack.api_client.requests.get")
def test_weather_api_client_missing_or_invalid_fields_no_retry(mock_get, bad_payload):
    mock_response = MagicMock()
    mock_response.json.return_value = bad_payload
    mock_get.return_value = mock_response

    client = WeatherApiClient(max_retries=3)
    with pytest.raises(ValueError):
        client.fetch_weather(32.0, 34.0)

    assert mock_get.call_count == 1