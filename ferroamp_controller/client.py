"""Ferroamp MQTT client for controlling EnergyHub systems."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

import paho.mqtt.client as mqtt

from .config import FerroampConfig
from .models import CommandResult, EsmStatus, EsoStatus, SsoStatus, SystemStatus
from .parser import (
    parse_control_response,
    parse_ehub,
    parse_esm,
    parse_eso,
    parse_sso,
)

logger = logging.getLogger(__name__)

# MQTT Topics
TOPIC_EHUB = "data/ehub"
TOPIC_ESO = "data/eso"
TOPIC_SSO = "data/sso"
TOPIC_ESM = "data/esm"
TOPIC_CONTROL_REQUEST = "control/request"
TOPIC_CONTROL_RESPONSE = "control/response"
TOPIC_CONTROL_RESULT = "control/result"

# Power limits
MIN_POWER = 500
MAX_POWER = 30000


class FerroampClient:
    """Client for controlling Ferroamp EnergyHub via MQTT.

    Example:
        ```python
        async with FerroampClient(config) as client:
            status = await client.get_status()
            print(f"Battery SoC: {status.soc}%")

            if status.soc < 20:
                result = await client.charge(2000)
                print(f"Charging: {result.message}")
        ```
    """

    def __init__(
        self,
        config: FerroampConfig | None = None,
        host: str | None = None,
        username: str | None = None,
        password: str | None = None,
        port: int = 1883,
        prefix: str = "extapi",
        timeout: float = 30.0,
    ) -> None:
        """Initialize Ferroamp client.

        Args:
            config: FerroampConfig object (alternative to individual params).
            host: MQTT broker hostname/IP.
            username: MQTT username.
            password: MQTT password.
            port: MQTT broker port.
            prefix: MQTT topic prefix.
            timeout: Command timeout in seconds.
        """
        if config is not None:
            self._host = config.host
            self._port = config.port
            self._username = config.username
            self._password = config.password
            self._prefix = config.prefix
            self._timeout = config.timeout
        else:
            self._host = host or ""
            self._port = port
            self._username = username or ""
            self._password = password or ""
            self._prefix = prefix
            self._timeout = timeout

        self._client: mqtt.Client | None = None
        self._connected = False
        self._loop: asyncio.AbstractEventLoop | None = None

        # Latest status data
        self._system_status: SystemStatus | None = None
        self._eso_status: dict[str, EsoStatus] = {}
        self._sso_status: dict[str, SsoStatus] = {}
        self._esm_status: dict[str, EsmStatus] = {}

        # Command response handling
        self._pending_commands: dict[str, asyncio.Future[CommandResult]] = {}

        # Callbacks for sensor updates
        self._on_ehub_update: Callable[[SystemStatus], None] | None = None
        self._on_eso_update: Callable[[EsoStatus], None] | None = None
        self._on_sso_update: Callable[[SsoStatus], None] | None = None
        self._on_esm_update: Callable[[EsmStatus], None] | None = None

    async def __aenter__(self) -> FerroampClient:
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.disconnect()

    def _topic(self, suffix: str) -> str:
        """Build full topic path with prefix."""
        return f"{self._prefix}/{suffix}"

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        connect_flags: Any,
        reason_code: Any,
        properties: Any = None,
    ) -> None:
        """Handle MQTT connection callback."""
        if reason_code == 0 or str(reason_code) == "Success":
            logger.info("Connected to Ferroamp MQTT broker")
            self._connected = True

            # Subscribe to data topics
            client.subscribe(self._topic(TOPIC_EHUB))
            client.subscribe(self._topic(TOPIC_ESO))
            client.subscribe(self._topic(TOPIC_SSO))
            client.subscribe(self._topic(TOPIC_ESM))

            # Subscribe to control response topics
            client.subscribe(self._topic(TOPIC_CONTROL_RESPONSE))
            client.subscribe(self._topic(TOPIC_CONTROL_RESULT))

            logger.debug("Subscribed to Ferroamp topics")
        else:
            logger.error(f"Failed to connect to MQTT broker: {reason_code}")
            self._connected = False

    def _on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        disconnect_flags: Any,
        reason_code: Any,
        properties: Any = None,
    ) -> None:
        """Handle MQTT disconnection callback."""
        logger.info(f"Disconnected from MQTT broker (reason={reason_code})")
        self._connected = False

    def _on_message(
        self, client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage
    ) -> None:
        """Handle incoming MQTT messages."""
        topic = msg.topic
        payload = msg.payload

        try:
            if topic == self._topic(TOPIC_EHUB):
                self._handle_ehub(payload)
            elif topic == self._topic(TOPIC_ESO):
                self._handle_eso(payload)
            elif topic == self._topic(TOPIC_SSO):
                self._handle_sso(payload)
            elif topic == self._topic(TOPIC_ESM):
                self._handle_esm(payload)
            elif topic in (
                self._topic(TOPIC_CONTROL_RESPONSE),
                self._topic(TOPIC_CONTROL_RESULT),
            ):
                self._handle_control_response(payload)
        except Exception as e:
            logger.error(f"Error processing message on {topic}: {e}")

    def _handle_ehub(self, payload: bytes) -> None:
        """Handle EHUB data message."""
        # Pass previous status to preserve fields not in this message
        status = parse_ehub(payload, self._system_status)
        self._system_status = status
        if self._on_ehub_update:
            self._on_ehub_update(status)

    def _handle_eso(self, payload: bytes) -> None:
        """Handle ESO data message."""
        status = parse_eso(payload)
        if status:
            self._eso_status[status.device_id] = status
            if self._on_eso_update:
                self._on_eso_update(status)

    def _handle_sso(self, payload: bytes) -> None:
        """Handle SSO data message."""
        status = parse_sso(payload)
        if status:
            self._sso_status[status.device_id] = status
            if self._on_sso_update:
                self._on_sso_update(status)

    def _handle_esm(self, payload: bytes) -> None:
        """Handle ESM data message."""
        status = parse_esm(payload)
        if status:
            self._esm_status[status.device_id] = status
            if self._on_esm_update:
                self._on_esm_update(status)

    def _handle_control_response(self, payload: bytes) -> None:
        """Handle control response/result message."""
        result = parse_control_response(payload)
        trans_id = result.trans_id

        if trans_id in self._pending_commands:
            future = self._pending_commands.pop(trans_id)
            if self._loop and not future.done():
                self._loop.call_soon_threadsafe(future.set_result, result)

    async def connect(self) -> None:
        """Connect to MQTT broker.

        Raises:
            ConnectionError: If connection fails.
        """
        if self._connected:
            return

        self._loop = asyncio.get_event_loop()

        # Create MQTT client
        self._client = mqtt.Client(
            client_id=f"ferroamp-controller-{uuid.uuid4().hex[:8]}",
            protocol=mqtt.MQTTv5,
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        )

        # Set callbacks
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

        # Set credentials
        self._client.username_pw_set(self._username, self._password)

        # Connect
        logger.info(f"Connecting to Ferroamp at {self._host}:{self._port}")
        try:
            self._client.connect(self._host, self._port)
        except Exception as e:
            raise ConnectionError(f"Failed to connect to {self._host}:{self._port}: {e}") from e

        # Start network loop in background thread
        self._client.loop_start()

        # Wait for connection
        for _ in range(50):  # 5 second timeout
            if self._connected:
                break
            await asyncio.sleep(0.1)

        if not self._connected:
            self._client.loop_stop()
            raise ConnectionError("Timeout waiting for MQTT connection")

    async def disconnect(self) -> None:
        """Disconnect from MQTT broker."""
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None
        self._connected = False

    @property
    def is_connected(self) -> bool:
        """Check if connected to MQTT broker."""
        return self._connected

    async def _send_command(
        self, cmd_name: str, power: int | None = None
    ) -> CommandResult:
        """Send control command and wait for response.

        Args:
            cmd_name: Command name (charge, discharge, auto).
            power: Power in watts (for charge/discharge).

        Returns:
            CommandResult with response details.

        Raises:
            ConnectionError: If not connected.
            TimeoutError: If command times out.
        """
        if not self._connected or not self._client:
            raise ConnectionError("Not connected to MQTT broker")

        trans_id = str(uuid.uuid1())

        # Build command payload
        cmd: dict[str, Any] = {"name": cmd_name}
        if power is not None:
            cmd["arg"] = power

        payload = {"transId": trans_id, "cmd": cmd}

        # Create future for response
        future: asyncio.Future[CommandResult] = asyncio.Future()
        self._pending_commands[trans_id] = future

        # Publish command
        topic = self._topic(TOPIC_CONTROL_REQUEST)
        logger.info(f"Sending command: {cmd_name} (power={power}) to {topic}")
        self._client.publish(topic, json.dumps(payload))

        # Wait for response with timeout
        try:
            result = await asyncio.wait_for(future, timeout=self._timeout)
            logger.info(f"Command result: {result.status} - {result.message}")
            return result
        except asyncio.TimeoutError:
            self._pending_commands.pop(trans_id, None)
            raise TimeoutError(f"Command {cmd_name} timed out after {self._timeout}s")

    async def charge(self, power: int) -> CommandResult:
        """Force battery charging at specified power.

        Args:
            power: Charging power in watts (500-30000).

        Returns:
            CommandResult with response details.

        Raises:
            ValueError: If power is out of range.
        """
        if not MIN_POWER <= power <= MAX_POWER:
            raise ValueError(f"Power must be between {MIN_POWER} and {MAX_POWER}W")
        return await self._send_command("charge", power)

    async def discharge(self, power: int) -> CommandResult:
        """Force battery discharging at specified power.

        Args:
            power: Discharging power in watts (500-30000).

        Returns:
            CommandResult with response details.

        Raises:
            ValueError: If power is out of range.
        """
        if not MIN_POWER <= power <= MAX_POWER:
            raise ValueError(f"Power must be between {MIN_POWER} and {MAX_POWER}W")
        return await self._send_command("discharge", power)

    async def auto(self) -> CommandResult:
        """Return battery to automatic mode.

        Returns:
            CommandResult with response details.
        """
        return await self._send_command("auto")

    async def get_status(self, timeout: float | None = None) -> SystemStatus:
        """Get current system status.

        Waits for EHUB data if not yet received.

        Args:
            timeout: Max seconds to wait for data (default: 5s).

        Returns:
            Current SystemStatus.

        Raises:
            TimeoutError: If no status received within timeout.
        """
        if timeout is None:
            timeout = 5.0

        if self._system_status is not None:
            return self._system_status

        # Wait for first EHUB message
        for _ in range(int(timeout * 10)):
            if self._system_status is not None:
                return self._system_status
            await asyncio.sleep(0.1)

        raise TimeoutError("No system status received")

    def get_eso_status(self) -> dict[str, EsoStatus]:
        """Get status of all ESO (battery) devices.

        Returns:
            Dictionary mapping device ID to EsoStatus.
        """
        return dict(self._eso_status)

    def get_sso_status(self) -> dict[str, SsoStatus]:
        """Get status of all SSO (solar) devices.

        Returns:
            Dictionary mapping device ID to SsoStatus.
        """
        return dict(self._sso_status)

    def get_esm_status(self) -> dict[str, EsmStatus]:
        """Get status of all ESM (battery module) devices.

        Returns:
            Dictionary mapping device ID to EsmStatus.
        """
        return dict(self._esm_status)

    def on_ehub_update(self, callback: Callable[[SystemStatus], None]) -> None:
        """Register callback for EHUB status updates.

        Args:
            callback: Function called with SystemStatus on each update.
        """
        self._on_ehub_update = callback

    def on_eso_update(self, callback: Callable[[EsoStatus], None]) -> None:
        """Register callback for ESO status updates.

        Args:
            callback: Function called with EsoStatus on each update.
        """
        self._on_eso_update = callback

    def on_sso_update(self, callback: Callable[[SsoStatus], None]) -> None:
        """Register callback for SSO status updates.

        Args:
            callback: Function called with SsoStatus on each update.
        """
        self._on_sso_update = callback

    def on_esm_update(self, callback: Callable[[EsmStatus], None]) -> None:
        """Register callback for ESM status updates.

        Args:
            callback: Function called with EsmStatus on each update.
        """
        self._on_esm_update = callback
