---
name: weather
description: Check current weather for a user-specified city with Open-Meteo. Use for current conditions or individual current metrics such as temperature, humidity, or wind.
---

# weather

1. Apply the request interpretation rules in AGENTS.md to the weather task,
   time frame, city, and any supplied geographic qualifiers. For example, if
   the task and city are unclear, ask “What would you like to know, and for
   which city?” Until all necessary clarifications are resolved, do not call
   the Weather Tool or Geocoding API, use web search, or request network
   permission for a weather call.
2. Read [the contract](../../../knowledge/weather/weather.md) and run
   [the tool](../../../tools/weather/weather.py) from the project root using
   `TOOL_ARGS` for current-weather requests. Pass the city as given, including
   Cyrillic names. Ordinary grammatical normalization of a correctly
   spelled, unambiguous name is allowed if it preserves the location
   (for example, “в Берлине” to “Берлин”). Preserve a supplied region or
   country qualifier in `city`. Use a country filter when the user has
   supplied a country and its code is known.
3. For `ambiguous_city` (UX-001), end the turn by showing every entry in
   `error.details.candidates` as a vertical numbered list in returned order,
   starting at 1. Use one entry per item. Show the name and include
   the region (`admin1`) and country when available. Ask the user to
   choose a number. Keep the mapping from each displayed number to its
   `location_id` from that same result across clarification turns.

   Wait for a subsequent user reply that uniquely selects one of the
   displayed entries by number or explicitly identifies one entry from
   the list. Only then call the tool with an object containing just
   that entry's `location_id`. Never select a candidate automatically,
   even if one entry exactly matches the requested city name. An earlier
   spelling confirmation, execution approval, or a reply such as “yes”
   to the numbered list does not select an entry. For an invalid number
   (including one outside the displayed range) or an ambiguous reply,
   ask the user again using the same numbering
   and make no tool call. If the user clearly requests a different city,
   discard the previous list and start a new search once the request is
   clear.

   For `location_confirmation_required`, show the single
   candidate with its region and country when available and ask the user to
   explicitly confirm it. Wait for the reply. Pass its `location_id` only
   after confirmation. If the user declines or the reply is ambiguous, ask
   for clarification before fetching a forecast. If the user gives a different
   city, start a new search once the request is clear. Python checks the
   match in the `city` branch. The agent is responsible for connecting an
   explicit user confirmation or choice to the subsequent `location_id` call.
   For `city_not_found`, ask for a corrected city or region.
   If the sandbox blocks network access, ask for permission to rerun the
   same Weather Tool command outside the sandbox. If permission is denied
   or unavailable, report the restriction. Use only this tool for weather
   data. Do not substitute HTTP commands, web search, or other sources.
   For other failures, report the reason briefly.
4. On success, answer briefly in the user's language. Include the city,
   local data time, conditions, temperature, feels-like temperature, humidity,
   and wind speed. If the user asked for a single metric, give that metric
   with the city and local data time. Use the reference for conditions and
   report unavailable details as such. Credit [Open-Meteo](https://open-meteo.com/)
   as the data source.
