"""Unit tests for battery_upower parsing utilities."""
import pytest

from server.services.collectors.battery_upower import (
    parse_upower_float,
    parse_upower_line,
    parse_upower_output,
)


def test_parse_upower_float_basic_case():
    """Test basic float parsing with unit."""
    result = parse_upower_float("83%", ("%"))
    assert result == 83.0


def test_parse_upower_float_multiple_units():
    """Test float parsing with multiple unit suffixes."""
    result = parse_upower_float("12.5 Wh", ("Wh", "W"))
    assert result == 12.5


def test_parse_upower_float_extracting_message():
    """Test extracting unit suffix from a message."""
    result = parse_upower_float("100 degrees C", ("degrees C", "°C"))
    assert result == 100.0


def test_parse_upower_float_invalid_input():
    """Test that parse_upower_float returns None for invalid input."""
    assert parse_upower_float("invalid", ("%",)) is None
    assert parse_upower_float("no digits", ("%",)) is None


def test_parse_upower_line_unknown_field():
    """Test parsing an unknown field discards the line."""
    raw_line = "unknown_field: some_value"
    result = {}
    parse_upower_line(raw_line, result)
    assert result == {}


def test_parse_upower_line_state_field():
    """Test parsing state field."""
    raw_line = "state: discharging"
    result = {}
    parse_upower_line(raw_line, result)
    assert result["state"] == "discharging"


def test_parse_upower_line_temperature_field():
    """Test parsing temperature field."""
    raw_line = "temperature: 32.4 degrees C"
    result = {}
    parse_upower_line(raw_line, result)
    assert result["temperature"] == 32.4


def test_parse_upower_line_percentage_field():
    """Test parsing percentage field."""
    raw_line = "percentage: 85%"
    result = {}
    parse_upower_line(raw_line, result)
    assert result["percentage"] == 85


def test_parse_upower_output_multiple_lines():
    """Test parsing complete upower output."""
    upower_output = """
  vendor:           Vendor1
  model:            Model1
  state:            discharging
  energy:           12.5 Wh
  energy-full:      15.0 Wh
  energy-rate:      4.2 W
  voltage:          3.85 V
  percentage:       83%
  temperature:      32.4 degrees C
"""
    result = parse_upower_output(upower_output)
    assert result["vendor"] == "Vendor1"
    assert result["model"] == "Model1"
    assert result["state"] == "discharging"
    assert result["energy"] == 12.5
    assert result["energy_full"] == 15.0
    assert result["energy_rate"] == 4.2
    assert result["voltage"] == 3.85
    assert result["percentage"] == 83
    assert result["temperature"] == 32.4


def test_parse_upower_output_empty_trailing_whitespace():
    """Test parsing output with trailing whitespace."""
    upower_output = "  vendor: Vendor1\n  model: Model1\n  percentage: 50%\n   \n"
    result = parse_upower_output(upower_output)
    assert result["vendor"] == "Vendor1"
    assert result["percentage"] == 50
