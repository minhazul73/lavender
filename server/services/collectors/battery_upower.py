"""
UPower CLI output parsers for battery telemetry.
"""

from __future__ import annotations

_UPOWER_FLOAT_UNITS: dict[str, tuple[str, ...]] = {
    "temperature": ("degrees C", "°C"),
    "voltage": ("V",),
    "energy rate": ("W",),
    "energy_rate": ("W",),
    "energy": ("Wh",),
    "energy full": ("Wh",),
    "energy_full": ("Wh",),
}

_UPOWER_STR_FIELDS: dict[str, str] = {
    "state": "state",
    "time to full": "time_to_full",
    "time_to_full": "time_to_full",
    "time to empty": "time_to_empty",
    "time_to_empty": "time_to_empty",
    "serial": "serial",
    "vendor": "vendor",
    "model": "model",
    "icon name": "icon_name",
    "icon_name": "icon_name",
}


def parse_upower_float(val: str, units: tuple[str, ...]) -> float | None:
    """Strip known unit suffixes from a upower field and parse as float."""
    cleaned = val
    for unit in units:
        cleaned = cleaned.replace(unit, "")
    try:
        return float(cleaned.strip())
    except ValueError:
        return None


def parse_upower_line(raw_line: str, result: dict) -> None:
    """Parse a single `key: value` line from `upower -i` output into result."""
    line = raw_line.strip()
    if ":" not in line:
        return
    key, _, val = line.partition(":")
    key = key.strip().lower().replace("-", " ").replace("_", " ")
    val = val.strip()

    if key == "percentage":
        parsed = parse_upower_float(val, ("%",))
        if parsed is not None:
            result["percentage"] = int(parsed)
    elif key == "capacity":
        parsed = parse_upower_float(val, ("%",))
        if parsed is not None:
            result["capacity"] = round(parsed, 1)
    elif key == "has history":
        result["has_history"] = val.lower() == "yes"
    elif key in _UPOWER_FLOAT_UNITS:
        parsed = parse_upower_float(val, _UPOWER_FLOAT_UNITS[key])
        if parsed is not None:
            result[key.replace(" ", "_")] = parsed
    elif key in _UPOWER_STR_FIELDS:
        result[_UPOWER_STR_FIELDS[key]] = val


def parse_upower_output(output: str) -> dict:
    """Parse full `upower -i` stdout text into a battery metric dictionary."""
    result: dict = {}
    for line in output.splitlines():
        parse_upower_line(line, result)
    return result
