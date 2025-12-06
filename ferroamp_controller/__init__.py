"""Ferroamp Controller - Python library for controlling Ferroamp EnergyHub systems.

Example usage:

    ```python
    import asyncio
    from ferroamp_controller import FerroampClient, FerroampConfig

    async def main():
        config = FerroampConfig(
            host="192.168.1.100",
            username="user",
            password="pass",
        )

        async with FerroampClient(config) as client:
            # Get current status
            status = await client.get_status()
            print(f"Battery SoC: {status.soc}%")
            print(f"Solar Power: {status.solar_power}W")

            # Control battery
            result = await client.charge(2000)  # Charge at 2000W
            print(f"Result: {result.message}")

            # Return to auto mode
            await client.auto()

    asyncio.run(main())
    ```

CLI usage:

    ```bash
    # Configure
    ferroamp config save --host 192.168.1.100 --username user --password pass

    # Control commands
    ferroamp charge 2000
    ferroamp discharge 1500
    ferroamp auto

    # Status commands
    ferroamp status
    ferroamp monitor
    ```
"""

from .client import FerroampClient
from .config import FerroampConfig, load_config, save_config
from .models import (
    CommandResult,
    EsmStatus,
    EsoStatus,
    PhaseValues,
    SsoStatus,
    SystemStatus,
)

__version__ = "0.1.0"

__all__ = [
    # Client
    "FerroampClient",
    # Config
    "FerroampConfig",
    "load_config",
    "save_config",
    # Models
    "CommandResult",
    "SystemStatus",
    "EsoStatus",
    "SsoStatus",
    "EsmStatus",
    "PhaseValues",
]
