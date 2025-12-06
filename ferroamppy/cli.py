"""Command-line interface for Ferroamp controller."""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

import click

from .client import FerroampClient
from .config import FerroampConfig, load_config, save_config

# Configure logging
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ferroamp_controller")


def run_async(coro):
    """Run async coroutine synchronously."""
    return asyncio.run(coro)


class Context:
    """CLI context for sharing configuration."""

    def __init__(self):
        self.config: FerroampConfig | None = None
        self.verbose: bool = False
        self.json_output: bool = False


pass_context = click.make_pass_decorator(Context, ensure=True)


@click.group()
@click.option(
    "--host",
    "-h",
    envvar="FERROAMP_HOST",
    help="MQTT broker hostname or IP address.",
)
@click.option(
    "--port",
    "-P",
    type=int,
    envvar="FERROAMP_PORT",
    help="MQTT broker port (default: 1883).",
)
@click.option(
    "--username",
    "-u",
    envvar="FERROAMP_USERNAME",
    help="MQTT username.",
)
@click.option(
    "--password",
    "-p",
    envvar="FERROAMP_PASSWORD",
    help="MQTT password.",
)
@click.option(
    "--prefix",
    envvar="FERROAMP_PREFIX",
    help="MQTT topic prefix (default: extapi).",
)
@click.option(
    "--config",
    "-c",
    "config_file",
    type=click.Path(exists=False, path_type=Path),
    help="Path to configuration file.",
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="Enable verbose output.",
)
@click.option(
    "--json",
    "-j",
    "json_output",
    is_flag=True,
    help="Output results as JSON.",
)
@pass_context
def main(
    ctx: Context,
    host: str | None,
    port: int | None,
    username: str | None,
    password: str | None,
    prefix: str | None,
    config_file: Path | None,
    verbose: bool,
    json_output: bool,
) -> None:
    """Ferroamp EnergyHub controller.

    Control your Ferroamp battery system via MQTT.

    Configuration can be provided via:
      - Command-line options (highest priority)
      - Environment variables (FERROAMP_HOST, FERROAMP_USERNAME, etc.)
      - Configuration file (~/.ferroamp.yaml or ./ferroamp.yaml)
    """
    ctx.verbose = verbose
    ctx.json_output = json_output
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.setLevel(logging.DEBUG)

    ctx.config = load_config(
        config_file=config_file,
        host=host,
        port=port,
        username=username,
        password=password,
        prefix=prefix,
    )


@main.command()
@click.argument("power", type=int)
@pass_context
def charge(ctx: Context, power: int) -> None:
    """Force battery charging at specified power (watts).

    POWER must be between 500 and 30000 watts.

    Example: ferroamp charge 2000
    """
    if not ctx.config or not ctx.config.is_valid():
        click.echo("Error: Missing configuration. Use --host, --username, --password", err=True)
        sys.exit(1)

    async def _charge():
        async with FerroampClient(ctx.config) as client:
            result = await client.charge(power)
            if ctx.json_output:
                click.echo(json.dumps({
                    "command": "charge",
                    "power": power,
                    "success": result.success,
                    "status": result.status,
                    "message": result.message,
                    "trans_id": result.trans_id,
                }))
            elif result.success:
                click.echo(f"Charging at {power}W: {result.message}")
            else:
                click.echo(f"Failed: {result.message}", err=True)
            if not result.success and not ctx.json_output:
                sys.exit(1)

    try:
        run_async(_charge())
    except ValueError as e:
        if ctx.json_output:
            click.echo(json.dumps({"command": "charge", "success": False, "error": str(e)}))
        else:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        if ctx.json_output:
            click.echo(json.dumps({"command": "charge", "success": False, "error": str(e)}))
        else:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.argument("power", type=int)
@pass_context
def discharge(ctx: Context, power: int) -> None:
    """Force battery discharging at specified power (watts).

    POWER must be between 500 and 30000 watts.

    Example: ferroamp discharge 1500
    """
    if not ctx.config or not ctx.config.is_valid():
        click.echo("Error: Missing configuration. Use --host, --username, --password", err=True)
        sys.exit(1)

    async def _discharge():
        async with FerroampClient(ctx.config) as client:
            result = await client.discharge(power)
            if ctx.json_output:
                click.echo(json.dumps({
                    "command": "discharge",
                    "power": power,
                    "success": result.success,
                    "status": result.status,
                    "message": result.message,
                    "trans_id": result.trans_id,
                }))
            elif result.success:
                click.echo(f"Discharging at {power}W: {result.message}")
            else:
                click.echo(f"Failed: {result.message}", err=True)
            if not result.success and not ctx.json_output:
                sys.exit(1)

    try:
        run_async(_discharge())
    except ValueError as e:
        if ctx.json_output:
            click.echo(json.dumps({"command": "discharge", "success": False, "error": str(e)}))
        else:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        if ctx.json_output:
            click.echo(json.dumps({"command": "discharge", "success": False, "error": str(e)}))
        else:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@pass_context
def auto(ctx: Context) -> None:
    """Return battery to automatic mode.

    Example: ferroamp auto
    """
    if not ctx.config or not ctx.config.is_valid():
        click.echo("Error: Missing configuration. Use --host, --username, --password", err=True)
        sys.exit(1)

    async def _auto():
        async with FerroampClient(ctx.config) as client:
            result = await client.auto()
            if ctx.json_output:
                click.echo(json.dumps({
                    "command": "auto",
                    "success": result.success,
                    "status": result.status,
                    "message": result.message,
                    "trans_id": result.trans_id,
                }))
            elif result.success:
                click.echo(f"Auto mode: {result.message}")
            else:
                click.echo(f"Failed: {result.message}", err=True)
            if not result.success and not ctx.json_output:
                sys.exit(1)

    try:
        run_async(_auto())
    except Exception as e:
        if ctx.json_output:
            click.echo(json.dumps({"command": "auto", "success": False, "error": str(e)}))
        else:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.option("--wait", "-w", type=float, default=10.0, help="Max seconds to wait for complete data.")
@pass_context
def status(ctx: Context, wait: float) -> None:
    """Show current system status.

    Example: ferroamp status
    """
    if not ctx.config or not ctx.config.is_valid():
        click.echo("Error: Missing configuration. Use --host, --username, --password", err=True)
        sys.exit(1)

    async def _status():
        async with FerroampClient(ctx.config) as client:
            # Wait for data to accumulate - SoC/SoH come less frequently
            # Poll until we have SoC data or timeout
            elapsed = 0.0
            poll_interval = 0.5
            while elapsed < wait:
                await asyncio.sleep(poll_interval)
                elapsed += poll_interval
                try:
                    system = await client.get_status(timeout=1.0)
                    # If we have SoC data, we're done waiting
                    if system.soc > 0:
                        break
                except TimeoutError:
                    continue

            try:
                system = await client.get_status(timeout=1.0)
                eso_devices = client.get_eso_status()
                sso_devices = client.get_sso_status()

                # Use ESO average SoC as fallback if system SoC not available
                display_soc = system.soc
                display_soh = system.soh
                if display_soc == 0 and eso_devices:
                    eso_socs = [e.soc for e in eso_devices.values() if e.soc > 0]
                    if eso_socs:
                        display_soc = sum(eso_socs) / len(eso_socs)

                if ctx.json_output:
                    output = {
                        "timestamp": system.timestamp.isoformat(),
                        "system": {
                            "soc": display_soc,
                            "soh": display_soh,
                            "battery_power": system.battery_power,
                            "solar_power": system.solar_power,
                            "grid_power": system.grid_power,
                            "consumption": system.consumption,
                            "grid_frequency": system.grid_frequency,
                            "rated_capacity": system.rated_capacity,
                            "system_state": system.system_state,
                        },
                        "eso": {
                            device_id: {
                                "soc": eso.soc,
                                "voltage": eso.voltage,
                                "current": eso.current,
                                "power": eso.power,
                                "temperature": eso.temperature,
                            }
                            for device_id, eso in eso_devices.items()
                        },
                        "sso": {
                            device_id: {
                                "voltage": sso.voltage,
                                "current": sso.current,
                                "power": sso.power,
                                "temperature": sso.temperature,
                            }
                            for device_id, sso in sso_devices.items()
                        },
                    }
                    click.echo(json.dumps(output))
                else:
                    click.echo(f"System Status (updated: {system.timestamp.strftime('%H:%M:%S')})")
                    click.echo(f"  Battery SoC:  {display_soc:.1f}%")
                    click.echo(f"  Battery SoH:  {display_soh:.1f}%")
                    click.echo(f"  Battery:      {system.battery_power:+.0f} W")
                    click.echo(f"  Solar:        {system.solar_power:.0f} W")
                    click.echo(f"  Grid:         {system.grid_power:+.0f} W")
                    click.echo(f"  Consumption:  {system.consumption:.0f} W")
                    click.echo(f"  Frequency:    {system.grid_frequency:.2f} Hz")
                    click.echo(f"  Capacity:     {system.rated_capacity:.0f} Wh")
                    if eso_devices:
                        click.echo("\nBattery Systems (ESO):")
                        for device_id, eso in eso_devices.items():
                            click.echo(f"  {device_id}: SoC={eso.soc:.1f}%, Power={eso.power:.0f}W, Temp={eso.temperature:.1f}C")
                    if sso_devices:
                        click.echo("\nSolar Strings (SSO):")
                        for device_id, sso in sso_devices.items():
                            click.echo(f"  {device_id}: Power={sso.power:.0f}W, Voltage={sso.voltage:.1f}V")

            except TimeoutError:
                if ctx.json_output:
                    click.echo(json.dumps({"error": "No data received from EnergyHub"}))
                else:
                    click.echo("Error: No data received from EnergyHub", err=True)
                sys.exit(1)

    try:
        run_async(_status())
    except Exception as e:
        if ctx.json_output:
            click.echo(json.dumps({"error": str(e)}))
        else:
            click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@main.command()
@click.option("--interval", "-i", type=float, default=1.0, help="Update interval in seconds.")
@pass_context
def monitor(ctx: Context, interval: float) -> None:
    """Monitor live sensor data stream.

    Press Ctrl+C to stop.

    Example: ferroamp monitor --interval 2
    """
    if not ctx.config or not ctx.config.is_valid():
        click.echo("Error: Missing configuration. Use --host, --username, --password", err=True)
        sys.exit(1)

    async def _monitor():
        async with FerroampClient(ctx.config) as client:
            click.echo("Monitoring Ferroamp data (Ctrl+C to stop)...")
            click.echo("-" * 60)

            try:
                while True:
                    try:
                        system = await client.get_status(timeout=5.0)
                        # Clear line and print status
                        click.echo(
                            f"\r{system.timestamp.strftime('%H:%M:%S')} | "
                            f"SoC: {system.soc:5.1f}% | "
                            f"Bat: {system.battery_power:+6.0f}W | "
                            f"Sol: {system.solar_power:5.0f}W | "
                            f"Grid: {system.grid_power:+6.0f}W | "
                            f"Load: {system.consumption:5.0f}W",
                            nl=False,
                        )
                    except TimeoutError:
                        click.echo("\rWaiting for data...", nl=False)

                    await asyncio.sleep(interval)
            except asyncio.CancelledError:
                pass

    try:
        run_async(_monitor())
    except KeyboardInterrupt:
        click.echo("\nMonitoring stopped.")
    except Exception as e:
        click.echo(f"\nError: {e}", err=True)
        sys.exit(1)


@main.group()
def config() -> None:
    """Manage configuration."""
    pass


@config.command("show")
@pass_context
def config_show(ctx: Context) -> None:
    """Show current configuration."""
    if ctx.config:
        click.echo("Current configuration:")
        click.echo(f"  Host:     {ctx.config.host or '(not set)'}")
        click.echo(f"  Port:     {ctx.config.port}")
        click.echo(f"  Username: {ctx.config.username or '(not set)'}")
        click.echo(f"  Password: {'*' * len(ctx.config.password) if ctx.config.password else '(not set)'}")
        click.echo(f"  Prefix:   {ctx.config.prefix}")
        click.echo(f"  Timeout:  {ctx.config.timeout}s")
        click.echo(f"  Valid:    {'Yes' if ctx.config.is_valid() else 'No'}")


@config.command("save")
@click.option("--host", "-h", required=True, help="MQTT broker hostname.")
@click.option("--username", "-u", required=True, help="MQTT username.")
@click.option("--password", "-p", required=True, help="MQTT password.")
@click.option("--port", "-P", type=int, default=1883, help="MQTT port.")
@click.option("--prefix", default="extapi", help="MQTT topic prefix.")
@click.option(
    "--path",
    type=click.Path(path_type=Path),
    help="Config file path (default: ~/.ferroamp.yaml).",
)
def config_save(
    host: str,
    username: str,
    password: str,
    port: int,
    prefix: str,
    path: Path | None,
) -> None:
    """Save configuration to file."""
    config = FerroampConfig(
        host=host,
        port=port,
        username=username,
        password=password,
        prefix=prefix,
    )

    saved_path = save_config(config, path)
    click.echo(f"Configuration saved to {saved_path}")


if __name__ == "__main__":
    main()
