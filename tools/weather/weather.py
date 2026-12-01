"""Fetch current weather for one location from Open-Meteo."""

import http.client
import json
import math
import os
import re
import unicodedata
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


GEOCODING = "https://geocoding-api.open-meteo.com/v1/"
FORECAST = "https://api.open-meteo.com/v1/forecast"
UNITS = {
    "temperature_2m": "°C",
    "apparent_temperature": "°C",
    "relative_humidity_2m": "%",
    "wind_speed_10m": "km/h",
}


class WeatherError(Exception):
    def __init__(self, code, stage, message, **details):
        super().__init__(message)
        self.payload = {"code": code, "stage": stage, "message": message}
        if details:
            self.payload["details"] = details


def parse_args(raw):
    try:
        args = json.loads(raw)
    except (ValueError, RecursionError):
        raise WeatherError("invalid_arguments", "input", "TOOL_ARGS must be valid JSON.")
    if not isinstance(args, dict):
        raise WeatherError("invalid_arguments", "input", "Expected a JSON object.")
    if set(args) == {"location_id"}:
        location_id = args["location_id"]
        if type(location_id) is int and location_id > 0:
            return args
        raise WeatherError("invalid_arguments", "input", "location_id must be a positive integer.")
    if "city" not in args or args.keys() - {"city", "country_code"}:
        raise WeatherError("invalid_arguments", "input", "Provide city or location_id.")
    city = args["city"]
    if isinstance(city, str):
        parts = [part.strip() for part in city.split(",")]
        if (
            2 <= len(city.strip()) <= 120
            and len(parts) <= 2
            and len(parts[0]) >= 2
            and all(parts)
            and not any(unicodedata.category(char) in {"Cc", "Cs"} for char in city)
        ):
            args["city"] = ", ".join(parts)
        else:
            raise WeatherError("invalid_arguments", "input", "Invalid city name or qualifier.")
    else:
        raise WeatherError("invalid_arguments", "input", "city must be a string.")
    if "country_code" in args:
        code = args["country_code"]
        if not isinstance(code, str) or not re.fullmatch(r"[A-Za-z]{2}", code):
            raise WeatherError("invalid_arguments", "input", "country_code must be two ASCII letters.")
        args["country_code"] = code.upper()
    return args


def request_json(endpoint, params, stage):
    url = f"{endpoint}?{urlencode(params)}"
    try:
        with urlopen(url, timeout=5) as response:
            payload = json.load(response)
    except HTTPError as exc:
        with exc:
            if endpoint == GEOCODING + "get" and exc.code == 400:
                try:
                    error = json.load(exc)
                except (ValueError, RecursionError, OSError, http.client.HTTPException):
                    error = None
                if (
                    isinstance(error, dict)
                    and error.get("error") is True
                    and error.get("reason") == "Location ID not found."
                ):
                    raise WeatherError("city_not_found", stage, "Location ID not found.") from exc
        raise WeatherError("http_error", stage, "Open-Meteo returned an HTTP error.", status=exc.code) from exc
    except TimeoutError as exc:
        raise WeatherError("timeout", stage, "Open-Meteo request timed out.") from exc
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise WeatherError("timeout", stage, "Open-Meteo request timed out.") from exc
        raise WeatherError("network_error", stage, "Could not connect to Open-Meteo.") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise WeatherError("network_error", stage, "Open-Meteo connection failed.") from exc
    except (ValueError, RecursionError) as exc:
        raise WeatherError("invalid_response", stage, "Expected valid JSON from Open-Meteo.") from exc
    if not isinstance(payload, dict):
        raise WeatherError("invalid_response", stage, "Expected a JSON object.")
    if payload.get("error") is True:
        reason = payload.get("reason")
        message = reason if isinstance(reason, str) and reason.strip() else "Open-Meteo reported an error."
        raise WeatherError("api_error", stage, message)
    return payload


def is_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def parse_location(record):
    if not isinstance(record, dict):
        raise WeatherError("invalid_response", "geocoding", "Expected a location object.")
    location_id = record.get("id")
    name = record.get("name")
    latitude = record.get("latitude")
    longitude = record.get("longitude")
    if (
        type(location_id) is not int or location_id <= 0
        or not isinstance(name, str) or not name.strip()
        or not is_number(latitude) or not -90 <= latitude <= 90
        or not is_number(longitude) or not -180 <= longitude <= 180
    ):
        raise WeatherError("invalid_response", "geocoding", "Invalid location ID, name or coordinates.")
    location = {"id": location_id, "name": name}
    for key in ("admin1", "country", "country_code"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            location[key] = value
    return location, latitude, longitude


def comparison_key(value):
    return unicodedata.normalize("NFC", unicodedata.normalize("NFC", value.strip()).casefold())


def geocode(args):
    stage = "geocoding"
    if "location_id" in args:
        record = request_json(GEOCODING + "get", {"id": args["location_id"]}, stage)
        location, latitude, longitude = parse_location(record)
        if location["id"] != args["location_id"]:
            raise WeatherError("invalid_response", stage, "Returned location ID does not match the request.")
        return location, latitude, longitude

    city = args["city"]
    has_cyrillic = any("CYRILLIC" in unicodedata.name(char, "") for char in city)
    params = {"name": city, "count": 10, "language": "ru" if has_cyrillic else "en"}
    if "country_code" in args:
        params["countryCode"] = args["country_code"]
    results = request_json(GEOCODING + "search", params, stage).get("results", [])
    if not isinstance(results, list):
        raise WeatherError("invalid_response", stage, "Expected a list of locations.")
    if not results:
        raise WeatherError("city_not_found", stage, "No matching location found.")
    matches = [parse_location(record) for record in results]
    if len(matches) > 1:
        raise WeatherError(
            "ambiguous_city", stage, "More than one location matched the query.",
            candidates=[location for location, _, _ in matches],
        )
    location, latitude, longitude = matches[0]
    name, _, qualifier = city.partition(",")
    if (
        comparison_key(name) != comparison_key(location["name"])
        or (
            qualifier and comparison_key(qualifier) not in {
                comparison_key(location.get("admin1", "")),
                comparison_key(location.get("country", "")),
            }
        )
        or (
            "country_code" in args
            and comparison_key(args["country_code"]) != comparison_key(location.get("country_code", ""))
        )
    ):
        raise WeatherError(
            "location_confirmation_required", stage,
            "The location name or geographic qualifier could not be confirmed.",
            candidates=[location],
        )
    return location, latitude, longitude


def current_weather(latitude, longitude):
    stage = "forecast"
    payload = request_json(FORECAST, {
        "latitude": latitude,
        "longitude": longitude,
        "current": ",".join((*UNITS, "weather_code")),
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "timezone": "auto",
        "timeformat": "iso8601",
    }, stage)
    current = payload.get("current")
    units = payload.get("current_units")
    timezone = payload.get("timezone")
    if not isinstance(current, dict) or not isinstance(units, dict):
        raise WeatherError("invalid_response", stage, "Missing current weather or units.")
    if not isinstance(timezone, str) or not timezone.strip():
        raise WeatherError("invalid_response", stage, "Missing timezone.")
    local_time = current.get("time")
    try:
        if not isinstance(local_time, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", local_time
        ):
            raise ValueError
        datetime.strptime(local_time, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise WeatherError("invalid_response", stage, "Invalid ISO 8601 local time.") from exc

    result = {"local_time": local_time, "timezone": timezone}
    for key, unit in UNITS.items():
        value = current.get(key)
        if not is_number(value) or units.get(key) != unit:
            raise WeatherError("invalid_response", stage, f"Invalid {key} value or unit.")
        result[key] = value
    if not 0 <= result["relative_humidity_2m"] <= 100 or result["wind_speed_10m"] < 0:
        raise WeatherError("invalid_response", stage, "Humidity or wind speed is out of range.")
    code = current.get("weather_code")
    if type(code) is not int or units.get("weather_code") != "wmo code":
        raise WeatherError("invalid_response", stage, "Invalid WMO weather code or unit.")
    result["weather_code"] = code
    return result


def main():
    try:
        args = parse_args(os.environ.get("TOOL_ARGS", ""))
        location, latitude, longitude = geocode(args)
        result = {
            "location": location,
            "current": current_weather(latitude, longitude),
            "units": UNITS,
        }
    except WeatherError as exc:
        print(json.dumps({"error": exc.payload}, allow_nan=False))
        return 1
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
