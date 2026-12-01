# AGENTS.md

## System diagnostics

Machine state (CPU, memory, disk, uptime, processes, ports, benchmark) is
collected only via the `system-stats` skill. Never gather these metrics
with ad-hoc shell commands; read-only: never kill processes or change
system settings.

## Request interpretation

Apply these rules before selecting a skill. Ask for clarification of every
unclear part of the task, time frame, or required parameters. Do not correct
or ignore typos in words that specify any of them, and do not treat a guess
as confirmation.

Carry unresolved questions forward across turns. An answer to one question
only resolves the part it addresses. If both the task and location are
unclear, ask one neutral question covering both without suggesting a city.
Wait for all necessary clarifications before taking the requested action.

## Current weather

Use the `weather` skill for current weather. Use a location explicitly
provided or confirmed by the user. Do not infer it from their IP address.
