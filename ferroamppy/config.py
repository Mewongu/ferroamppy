"""Configuration management for Ferroamp controller."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# Default configuration file locations
CONFIG_LOCATIONS = [
    Path("./ferroamp.yaml"),
    Path("./ferroamp.yml"),
    Path.home() / ".ferroamp.yaml",
    Path.home() / ".ferroamp.yml",
    Path.home() / ".config" / "ferroamp" / "config.yaml",
]

# Environment variable prefix
ENV_PREFIX = "FERROAMP_"


@dataclass
class FerroampConfig:
    """Configuration for Ferroamp MQTT connection."""

    host: str = ""
    port: int = 1883
    username: str = ""
    password: str = ""
    prefix: str = "extapi"
    timeout: float = 30.0  # Command timeout in seconds

    def is_valid(self) -> bool:
        """Check if configuration has required fields."""
        return bool(self.host and self.username and self.password)

    def to_dict(self) -> dict[str, Any]:
        """Convert config to dictionary."""
        return {
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "password": self.password,
            "prefix": self.prefix,
            "timeout": self.timeout,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FerroampConfig:
        """Create config from dictionary."""
        return cls(
            host=data.get("host", ""),
            port=data.get("port", 1883),
            username=data.get("username", ""),
            password=data.get("password", ""),
            prefix=data.get("prefix", "extapi"),
            timeout=data.get("timeout", 30.0),
        )


def load_config_file(path: Path | None = None) -> dict[str, Any]:
    """Load configuration from YAML file.

    Args:
        path: Explicit path to config file, or None to search default locations.

    Returns:
        Configuration dictionary, or empty dict if not found.
    """
    if path is not None:
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f) or {}
        return {}

    # Search default locations
    for config_path in CONFIG_LOCATIONS:
        if config_path.exists():
            with open(config_path) as f:
                return yaml.safe_load(f) or {}

    return {}


def load_config_env() -> dict[str, Any]:
    """Load configuration from environment variables.

    Supported variables:
        FERROAMP_HOST - MQTT broker hostname/IP
        FERROAMP_PORT - MQTT broker port
        FERROAMP_USERNAME - MQTT username
        FERROAMP_PASSWORD - MQTT password
        FERROAMP_PREFIX - MQTT topic prefix
        FERROAMP_TIMEOUT - Command timeout

    Returns:
        Configuration dictionary from environment.
    """
    config: dict[str, Any] = {}

    if host := os.environ.get(f"{ENV_PREFIX}HOST"):
        config["host"] = host

    if port := os.environ.get(f"{ENV_PREFIX}PORT"):
        config["port"] = int(port)

    if username := os.environ.get(f"{ENV_PREFIX}USERNAME"):
        config["username"] = username

    if password := os.environ.get(f"{ENV_PREFIX}PASSWORD"):
        config["password"] = password

    if prefix := os.environ.get(f"{ENV_PREFIX}PREFIX"):
        config["prefix"] = prefix

    if timeout := os.environ.get(f"{ENV_PREFIX}TIMEOUT"):
        config["timeout"] = float(timeout)

    return config


def load_config(
    config_file: Path | None = None,
    host: str | None = None,
    port: int | None = None,
    username: str | None = None,
    password: str | None = None,
    prefix: str | None = None,
    timeout: float | None = None,
) -> FerroampConfig:
    """Load configuration with priority: CLI args > env vars > config file.

    Args:
        config_file: Path to configuration file.
        host: MQTT broker hostname (overrides other sources).
        port: MQTT broker port (overrides other sources).
        username: MQTT username (overrides other sources).
        password: MQTT password (overrides other sources).
        prefix: MQTT topic prefix (overrides other sources).
        timeout: Command timeout (overrides other sources).

    Returns:
        Merged FerroampConfig object.
    """
    # Start with defaults
    config: dict[str, Any] = FerroampConfig().to_dict()

    # Layer 1: Config file (lowest priority)
    file_config = load_config_file(config_file)
    config.update({k: v for k, v in file_config.items() if v is not None})

    # Layer 2: Environment variables
    env_config = load_config_env()
    config.update({k: v for k, v in env_config.items() if v is not None})

    # Layer 3: CLI arguments (highest priority)
    if host is not None:
        config["host"] = host
    if port is not None:
        config["port"] = port
    if username is not None:
        config["username"] = username
    if password is not None:
        config["password"] = password
    if prefix is not None:
        config["prefix"] = prefix
    if timeout is not None:
        config["timeout"] = timeout

    return FerroampConfig.from_dict(config)


def save_config(config: FerroampConfig, path: Path | None = None) -> Path:
    """Save configuration to YAML file.

    Args:
        config: Configuration to save.
        path: Path to save to, or None for default location.

    Returns:
        Path where config was saved.
    """
    if path is None:
        path = Path.home() / ".ferroamp.yaml"

    # Ensure parent directory exists
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w") as f:
        yaml.safe_dump(config.to_dict(), f, default_flow_style=False)

    return path
