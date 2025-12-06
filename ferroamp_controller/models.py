"""Data models for Ferroamp controller."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class CommandResult:
    """Result of a control command."""

    success: bool
    trans_id: str
    status: str
    message: str

    @classmethod
    def from_response(cls, trans_id: str, status: str, message: str) -> CommandResult:
        """Create CommandResult from MQTT response."""
        return cls(
            success=status.lower() == "ack",
            trans_id=trans_id,
            status=status,
            message=message,
        )


@dataclass(frozen=True)
class PhaseValues:
    """Container for three-phase values."""

    l1: float
    l2: float
    l3: float

    @property
    def total(self) -> float:
        """Return sum of all phases."""
        return self.l1 + self.l2 + self.l3

    @property
    def minimum(self) -> float:
        """Return minimum phase value."""
        return min(self.l1, self.l2, self.l3)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PhaseValues | None:
        """Create PhaseValues from MQTT data dict."""
        if data is None:
            return None
        l1 = data.get("L1")
        l2 = data.get("L2")
        l3 = data.get("L3")
        if l1 is None and l2 is None and l3 is None:
            return None
        return cls(
            l1=float(l1) if l1 is not None else 0.0,
            l2=float(l2) if l2 is not None else 0.0,
            l3=float(l3) if l3 is not None else 0.0,
        )


@dataclass
class SystemStatus:
    """Current system status from EnergyHub."""

    # State of charge/health
    soc: float = 0.0  # Battery state of charge (%)
    soh: float = 0.0  # Battery state of health (%)

    # Power values (W)
    battery_power: float = 0.0  # Positive = charging, negative = discharging
    solar_power: float = 0.0  # Current PV production
    grid_power: float = 0.0  # Positive = import, negative = export
    consumption: float = 0.0  # Household consumption

    # System state
    system_state: int = 0
    rated_capacity: float = 0.0  # Total battery capacity (Wh)

    # Grid frequency
    grid_frequency: float = 0.0  # Hz

    # Voltages (3-phase)
    grid_voltage: PhaseValues | None = None

    # Timestamp
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __str__(self) -> str:
        """Human-readable status string."""
        return (
            f"SystemStatus(\n"
            f"  SoC: {self.soc:.1f}%, SoH: {self.soh:.1f}%\n"
            f"  Battery: {self.battery_power:.0f}W, Solar: {self.solar_power:.0f}W\n"
            f"  Grid: {self.grid_power:.0f}W, Consumption: {self.consumption:.0f}W\n"
            f"  Capacity: {self.rated_capacity:.0f}Wh, State: {self.system_state}\n"
            f"  Timestamp: {self.timestamp.isoformat()}\n"
            f")"
        )


@dataclass
class EsoStatus:
    """Status of an ESO (Energy Storage Optimizer / Battery)."""

    device_id: str
    soc: float = 0.0  # State of charge (%)
    voltage: float = 0.0  # Battery voltage (V)
    current: float = 0.0  # Battery current (A)
    power: float = 0.0  # Calculated power (W)
    temperature: float = 0.0  # PCB temperature (C)
    energy_produced: float = 0.0  # Total energy produced (kWh)
    energy_consumed: float = 0.0  # Total energy consumed (kWh)
    faultcode: int = 0
    relay_status: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __str__(self) -> str:
        """Human-readable status string."""
        return (
            f"EsoStatus({self.device_id}: "
            f"SoC={self.soc:.1f}%, Power={self.power:.0f}W, "
            f"Temp={self.temperature:.1f}C)"
        )


@dataclass
class SsoStatus:
    """Status of an SSO (Solar String Optimizer)."""

    device_id: str
    voltage: float = 0.0  # PV string voltage (V)
    current: float = 0.0  # PV string current (A)
    power: float = 0.0  # Calculated power (W)
    energy: float = 0.0  # Total energy (kWh)
    temperature: float = 0.0  # Temperature (C)
    faultcode: int = 0
    relay_status: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __str__(self) -> str:
        """Human-readable status string."""
        return (
            f"SsoStatus({self.device_id}: "
            f"Power={self.power:.0f}W, Voltage={self.voltage:.1f}V, "
            f"Temp={self.temperature:.1f}C)"
        )


@dataclass
class EsmStatus:
    """Status of an ESM (Energy Storage Module / Battery module)."""

    device_id: str
    soc: float = 0.0  # State of charge (%)
    voltage: float = 0.0  # Module voltage (V)
    current: float = 0.0  # Module current (A)
    temperature: float = 0.0  # Temperature (C)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __str__(self) -> str:
        """Human-readable status string."""
        return (
            f"EsmStatus({self.device_id}: "
            f"SoC={self.soc:.1f}%, Voltage={self.voltage:.1f}V, "
            f"Temp={self.temperature:.1f}C)"
        )
