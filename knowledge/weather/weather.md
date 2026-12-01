# weather reference

Run `python3 tools/weather/weather.py` from the repository root with a JSON
object in the `TOOL_ARGS` environment variable.

## Input

| Field | Contract |
|---|---|
| `city` | Unicode string, 2–120 characters after trimming, with no control characters or unpaired surrogates. The name must have at least two characters. One nonempty country or first-level region qualifier may follow a comma. |
| `country_code` | Optional with `city` only. Two ASCII letters, normalized to uppercase. Open-Meteo applies the country filter. |
| `location_id` | Positive integer from a Geocoding result. Supply this field alone. |

Provide either `city` or `location_id`. Unknown fields and booleans in numeric
fields are invalid. Search uses UTF-8 query encoding and sends `language=ru`
when the city string contains a Cyrillic character, and `language=en`
otherwise. This rule supports Russian and Latin-script names and does not
identify the language of arbitrary place names. Up to ten matches
are returned by the API, which can use prefix matching. Multiple results
require a choice even when one has an exact name.

For a single result, Python checks that the city before the comma matches
the returned localized `name`. If a comma qualifier was supplied, it must
match the returned `admin1` or `country`. If `country_code` was supplied, it
must match the returned `country_code` as a separate condition. The full
`city` string and any country filter are still sent to the search endpoint.
Each comparison uses trim → Unicode NFC → casefold → NFC and full equality.
A missing required field or a different spelling requires confirmation.
Python performs no translation, transliteration, typo correction, or
grammatical normalization during comparison.

On `location_confirmation_required`, the tool exits with code 1 before
calling the Forecast API. The agent presents the candidate and waits for
explicit confirmation before calling with `location_id`. Python checks
name and qualifiers in the `city` branch and validates the returned ID
in the `location_id` branch. The agent connects the user's confirmation
or choice to the ID it passes.

## Output

The process writes one JSON object to stdout. Exit status is 0 for success
and 1 for a handled error. This example uses illustrative weather values.

```json
{
  "location": {"id": 2950159, "name": "Berlin", "country_code": "DE"},
  "current": {
    "local_time": "2026-12-01T14:15",
    "timezone": "Europe/Berlin",
    "temperature_2m": 4.2,
    "apparent_temperature": 1.3,
    "relative_humidity_2m": 81,
    "wind_speed_10m": 14.6,
    "weather_code": 3
  },
  "units": {
    "temperature_2m": "°C",
    "apparent_temperature": "°C",
    "relative_humidity_2m": "%",
    "wind_speed_10m": "km/h"
  }
}
```

The location object always includes `id` and `name`. It can include
`admin1`, `country` and `country_code`. All shown `current` fields are
required. Numeric weather values are finite and humidity is in 0–100%.
Wind is measured at 10 m and is nonnegative. `local_time` is the API's
ISO 8601 local timestamp (`YYYY-MM-DDTHH:MM`) in the returned `timezone`.
It identifies when the model data are valid. Current conditions use
15-minute model data. [Weather Forecast API](https://open-meteo.com/en/docs)

## WMO weather codes

Codes listed by Open-Meteo, with intensities ordered as listed within each row.

| Code | Conditions |
|---|---|
| 0 | Clear sky |
| 1, 2, 3 | Mainly clear, partly cloudy, overcast |
| 45, 48 | Fog, fog depositing rime |
| 51, 53, 55 | Light, moderate, dense drizzle |
| 56, 57 | Light, dense freezing drizzle |
| 61, 63, 65 | Slight, moderate, heavy rain |
| 66, 67 | Light, heavy freezing rain |
| 71, 73, 75 | Slight, moderate, heavy snowfall |
| 77 | Snow grains |
| 80, 81, 82 | Slight, moderate, violent rain showers |
| 85, 86 | Slight, heavy snow showers |
| 95 | Slight or moderate thunderstorm |
| 96, 99 | Thunderstorm with slight or heavy hail |

An unlisted integer remains usable as a raw code. Its condition description
is unavailable. [Open-Meteo weather code reference](https://open-meteo.com/en/docs)

## Errors

An error contains `error.code`, `error.stage` and `error.message`.
The stage is `input`, `geocoding` or `forecast`. Some errors add
`error.details`.

```json
{
  "error": {
    "code": "ambiguous_city",
    "stage": "geocoding",
    "message": "More than one location matched the query.",
    "details": {
      "candidates": [
        {"id": 4250542, "name": "Springfield", "admin1": "Illinois"},
        {"id": 4409896, "name": "Springfield", "admin1": "Missouri"}
      ]
    }
  }
}
```

| Code | Meaning |
|---|---|
| `invalid_arguments` | Invalid or absent `TOOL_ARGS`. No network request was made. |
| `city_not_found` | Search returned no results, or the ID lookup returned HTTP 400 with `error: true` and reason `Location ID not found.`. |
| `ambiguous_city` | Multiple results. `details.candidates` holds location objects and no forecast is fetched. |
| `location_confirmation_required` | A single result did not confirm the requested name or a geographic qualifier. `details.candidates` contains one location object. No forecast is fetched. |
| `http_error` | An HTTP failure, with the status in `details.status`. Status 429 indicates rate limiting. |
| `network_error` | A connection, DNS, TLS or HTTP transport failure. |
| `timeout` | A socket operation timed out. The timeout is five seconds. |
| `invalid_response` | Invalid JSON, unexpected response structure, missing required data, or invalid value or unit. |
| `api_error` | The response had a successful HTTP status and an API error flag. |

The tool uses one request per stage, with no automatic retries or partial
weather output. An unreadable or unrecognized HTTP 400 from an ID lookup
remains `http_error`. See the [Geocoding API specification](https://github.com/open-meteo/geocoding-api/blob/main/openapi/geocoding.yml)
and [lookup handler](https://github.com/open-meteo/geocoding-api/blob/main/Sources/App/GeocodingapiController.swift).
