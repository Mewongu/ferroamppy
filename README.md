# Ferroamp Controller

Python library and CLI for controlling Ferroamp EnergyHub battery systems via MQTT.

## Installation

```bash
pip install -e .
```

## Configuration

Configuration can be provided via (in order of priority):

1. **CLI arguments** - `--host`, `--username`, `--password`
2. **Environment variables** - `FERROAMP_HOST`, `FERROAMP_USERNAME`, `FERROAMP_PASSWORD`
3. **Config file** - `~/.ferroamp.yaml` or `./ferroamp.yaml`

### Save configuration

```bash
ferroamp config save --host 192.168.1.100 --username myuser --password mypass
```

This creates `~/.ferroamp.yaml`:

```yaml
host: 192.168.1.100
port: 1883
username: myuser
password: mypass
prefix: extapi
timeout: 30.0
```

## CLI Usage

```bash
# Control commands
ferroamp charge 2000       # Force charge at 2000W
ferroamp discharge 1500    # Force discharge at 1500W
ferroamp auto              # Return to automatic mode

# Status commands
ferroamp status            # Show current system status
ferroamp monitor           # Live sensor data stream (Ctrl+C to stop)

# Configuration
ferroamp config show       # Show current configuration
ferroamp config save ...   # Save configuration to file
```

### Examples

```bash
# One-time command with inline credentials
ferroamp --host 192.168.1.100 --username user --password pass charge 2000

# Using environment variables
export FERROAMP_HOST=192.168.1.100
export FERROAMP_USERNAME=user
export FERROAMP_PASSWORD=pass
ferroamp status

# Verbose output for debugging
ferroamp -v status
```

### JSON Output

Use `--json` or `-j` for machine-readable JSON output:

```bash
# Get status as JSON
ferroamp --json status

# Parse with jq
ferroamp --json status | jq '.system.soc'

# Command results as JSON
ferroamp --json charge 2000
ferroamp --json auto
```

Example status output:

```json
{
  "timestamp": "2025-12-06T12:27:28.351434+00:00",
  "system": {
    "soc": 10.0,
    "soh": 99.0,
    "battery_power": 0.0,
    "solar_power": 172.4,
    "grid_power": 1048.6,
    "consumption": 1177.8,
    "grid_frequency": 49.95,
    "rated_capacity": 17760.0,
    "system_state": 4101
  },
  "eso": {
    "24040318": {"soc": 10.0, "voltage": 475.4, "current": 0.0, "power": 0.0, "temperature": 18.7},
    "24020244": {"soc": 10.0, "voltage": 475.4, "current": 0.0, "power": 0.0, "temperature": 17.8}
  },
  "sso": {
    "PS00990-A04-S23091424": {"voltage": 446.5, "current": 0.39, "power": 172.8, "temperature": 20.2}
  }
}
```

Example command output:

```json
{"command": "auto", "success": true, "status": "ack", "message": "sending cmd to ESOs", "trans_id": "..."}
```

## Library Usage

### Basic Example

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
        print(f"Grid Power: {status.grid_power}W")

        # Control battery
        result = await client.charge(2000)
        print(f"Result: {result.message}")

        # Return to auto mode
        await client.auto()

asyncio.run(main())
```

### Planner Example (runs every minute)

```python
import asyncio
from ferroamp_controller import FerroampClient, FerroampConfig, SystemStatus

async def planning_cycle(client: FerroampClient) -> None:
    """Called every minute by your scheduler."""
    status: SystemStatus = await client.get_status()

    # Access sensor data for decision-making
    soc = status.soc                    # Battery state of charge (%)
    battery_power = status.battery_power # Current power (W, +charge/-discharge)
    solar_power = status.solar_power     # PV production (W)
    grid_power = status.grid_power       # Grid (W, +import/-export)
    consumption = status.consumption     # Household load (W)

    # Your control logic
    if soc < 20:
        await client.charge(2000)
    elif soc > 80 and solar_power < 500:
        await client.discharge(1500)
    else:
        await client.auto()

async def main():
    config = FerroampConfig(
        host="192.168.1.100",
        username="user",
        password="pass",
    )

    async with FerroampClient(config) as client:
        while True:
            await planning_cycle(client)
            await asyncio.sleep(60)

asyncio.run(main())
```

### Sensor Callbacks

```python
async def main():
    async with FerroampClient(config) as client:
        # Register callback for real-time updates
        def on_status_update(status):
            print(f"SoC: {status.soc}%, Solar: {status.solar_power}W")

        client.on_ehub_update(on_status_update)

        # Keep running to receive updates
        await asyncio.sleep(3600)
```

## Available Control Commands

| Method | Parameters | Description |
|--------|------------|-------------|
| `charge(power)` | power: 500-30000 W | Force battery charging |
| `discharge(power)` | power: 500-30000 W | Force battery discharging |
| `auto()` | - | Return to automatic mode |

## Sensor Data

### SystemStatus (from EnergyHub)

| Field | Type | Description |
|-------|------|-------------|
| `soc` | float | Battery state of charge (%) |
| `soh` | float | Battery state of health (%) |
| `battery_power` | float | Battery power in W (+charge/-discharge) |
| `solar_power` | float | PV production in W |
| `grid_power` | float | Grid power in W (+import/-export) |
| `consumption` | float | Household consumption in W |
| `grid_frequency` | float | Grid frequency in Hz |
| `rated_capacity` | float | Total battery capacity in Wh |
| `system_state` | int | EnergyHub system state |
| `timestamp` | datetime | Last update time (UTC) |

### Device-specific Status

- `EsoStatus` - Battery system data (per ESO device)
- `SsoStatus` - Solar string data (per SSO device)
- `EsmStatus` - Battery module data (per ESM device)

Access via:
```python
eso_devices = client.get_eso_status()  # dict[str, EsoStatus]
sso_devices = client.get_sso_status()  # dict[str, SsoStatus]
esm_devices = client.get_esm_status()  # dict[str, EsmStatus]
```

## MQTT Protocol

This library communicates with the Ferroamp EnergyHub via MQTT:

- **Data topics** (subscribed):
  - `extapi/data/ehub` - EnergyHub data (1s interval)
  - `extapi/data/eso` - Battery system data (5s interval)
  - `extapi/data/sso` - Solar optimizer data (5s interval)
  - `extapi/data/esm` - Battery module data (60s interval)

- **Control topics**:
  - `extapi/control/request` - Send commands
  - `extapi/control/response` - Command acknowledgment
  - `extapi/control/result` - Command result

## Prerequisites

- MQTT access must be enabled by contacting [Ferroamp Support](https://ferroamp.com/en/contact/)
- You'll receive MQTT credentials (username/password) for your EnergyHub

## License

MIT
