"""MQTT message parsing utilities for Ferroamp controller."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from .models import (
    CommandResult,
    EsmStatus,
    EsoStatus,
    PhaseValues,
    SsoStatus,
    SystemStatus,
)

# Energy conversion constant (uWs to kWh)
ENERGY_CONVERSION_FACTOR = 3_600_000_000


def parse_json(payload: bytes | str) -> dict[str, Any]:
    """Parse MQTT message payload to dictionary."""
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    return json.loads(payload)


def get_float(event: dict[str, Any], key: str) -> float | None:
    """Get float value for a key from event."""
    val = event.get(key)
    if val is None:
        return None
    return float(val["val"])


def get_int(event: dict[str, Any], key: str) -> int | None:
    """Get integer value for a key from event."""
    val = event.get(key)
    if val is None:
        return None
    return int(float(val["val"]))


def get_string(event: dict[str, Any], key: str) -> str | None:
    """Get string value for a key from event."""
    val = event.get(key)
    if val is None:
        return None
    return val["val"]


def get_id(event: dict[str, Any]) -> str | None:
    """Extract device ID from event."""
    id_val = event.get("id")
    if id_val is not None:
        return id_val.get("val")
    return None


def get_phases(event: dict[str, Any], key: str) -> PhaseValues | None:
    """Get three-phase values for a key from event."""
    phases = event.get(key)
    return PhaseValues.from_dict(phases)


def convert_to_kwh(value: float) -> float:
    """Convert energy value from uWs to kWh."""
    return value / ENERGY_CONVERSION_FACTOR


def parse_ehub(payload: bytes | str, previous: SystemStatus | None = None) -> SystemStatus:
    """Parse EHUB (EnergyHub) MQTT message to SystemStatus.

    Topic: extapi/data/ehub

    Args:
        payload: MQTT message payload.
        previous: Previous status to merge with (preserves missing fields).
    """
    event = parse_json(payload)
    now = datetime.now(timezone.utc)

    # Start with previous values or defaults
    prev = previous or SystemStatus()

    # Extract power values (note: wpv/wbat are ENERGY in µWs, ppv/pbat are POWER in W)
    # ppv = solar power, pbat = battery power (positive = discharging)
    # pext = external/grid power (3-phase)

    solar_power = get_float(event, "ppv")
    battery_power = get_float(event, "pbat")

    # Grid power from phases
    grid_phases = get_phases(event, "pext")
    grid_power = grid_phases.total if grid_phases else None

    # Consumption from phases
    load_phases = get_phases(event, "pload")
    consumption = load_phases.total if load_phases else None

    # If consumption not available, calculate it
    if consumption is None and solar_power is not None and grid_power is not None and battery_power is not None:
        consumption = solar_power + grid_power + battery_power

    # Grid voltage
    grid_voltage = get_phases(event, "ul")

    # Get optional fields, preserving previous values if not present
    soc = get_float(event, "soc")
    soh = get_float(event, "soh")
    system_state = get_int(event, "state")
    rated_capacity = get_float(event, "ratedcap")
    grid_frequency = get_float(event, "gridfreq")

    return SystemStatus(
        soc=soc if soc is not None else prev.soc,
        soh=soh if soh is not None else prev.soh,
        battery_power=battery_power if battery_power is not None else prev.battery_power,
        solar_power=solar_power if solar_power is not None else prev.solar_power,
        grid_power=grid_power if grid_power is not None else prev.grid_power,
        consumption=consumption if consumption is not None else prev.consumption,
        system_state=system_state if system_state is not None else prev.system_state,
        rated_capacity=rated_capacity if rated_capacity is not None else prev.rated_capacity,
        grid_frequency=grid_frequency if grid_frequency is not None else prev.grid_frequency,
        grid_voltage=grid_voltage if grid_voltage is not None else prev.grid_voltage,
        timestamp=now,
    )


def parse_eso(payload: bytes | str) -> EsoStatus | None:
    """Parse ESO (battery system) MQTT message.

    Topic: extapi/data/eso
    """
    event = parse_json(payload)
    device_id = get_id(event)
    if not device_id:
        return None

    now = datetime.now(timezone.utc)

    voltage = get_float(event, "ubat") or 0.0
    current = get_float(event, "ibat") or 0.0
    power = voltage * current  # Calculate power from V * A

    # Energy values are in uWs, convert to kWh
    energy_produced_raw = get_float(event, "wbatprod") or 0.0
    energy_consumed_raw = get_float(event, "wbatcons") or 0.0

    return EsoStatus(
        device_id=device_id,
        soc=get_float(event, "soc") or 0.0,
        voltage=voltage,
        current=current,
        power=power,
        temperature=get_float(event, "temp") or 0.0,
        energy_produced=convert_to_kwh(energy_produced_raw),
        energy_consumed=convert_to_kwh(energy_consumed_raw),
        faultcode=get_int(event, "faultcode") or 0,
        relay_status=get_string(event, "relaystatus") or "",
        timestamp=now,
    )


def parse_sso(payload: bytes | str) -> SsoStatus | None:
    """Parse SSO (solar string optimizer) MQTT message.

    Topic: extapi/data/sso
    """
    event = parse_json(payload)
    device_id = get_id(event)
    if not device_id:
        return None

    now = datetime.now(timezone.utc)

    voltage = get_float(event, "upv") or 0.0
    current = get_float(event, "ipv") or 0.0
    power = voltage * current  # Calculate power from V * A

    # Energy in uWs, convert to kWh
    energy_raw = get_float(event, "wpv") or 0.0

    return SsoStatus(
        device_id=device_id,
        voltage=voltage,
        current=current,
        power=power,
        energy=convert_to_kwh(energy_raw),
        temperature=get_float(event, "temp") or 0.0,
        faultcode=get_int(event, "faultcode") or 0,
        relay_status=get_string(event, "relaystatus") or "",
        timestamp=now,
    )


def parse_esm(payload: bytes | str) -> EsmStatus | None:
    """Parse ESM (battery module) MQTT message.

    Topic: extapi/data/esm
    """
    event = parse_json(payload)
    device_id = get_id(event)
    if not device_id:
        return None

    now = datetime.now(timezone.utc)

    return EsmStatus(
        device_id=device_id,
        soc=get_float(event, "soc") or 0.0,
        voltage=get_float(event, "udc") or 0.0,
        current=get_float(event, "idc") or 0.0,
        temperature=get_float(event, "temp") or 0.0,
        timestamp=now,
    )


def parse_control_response(payload: bytes | str) -> CommandResult:
    """Parse control response/result MQTT message.

    Topics: extapi/control/response, extapi/control/result
    """
    event = parse_json(payload)
    trans_id = event.get("transId", "")
    status = event.get("status", "")
    message = event.get("msg", "")

    return CommandResult.from_response(trans_id, status, message)
