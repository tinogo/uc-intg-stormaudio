"""
Remote Two/3 Integration Driver.

This is the main entry point for the integration driver. It initializes
the driver, sets up logging, and starts the integration API.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import asyncio

from ucapi_framework import BaseConfigManager, BaseIntegrationDriver, get_config_path

from uc_intg_stormaudio.config import StormAudioConfig
from uc_intg_stormaudio.device import StormAudioDevice
from uc_intg_stormaudio.discover import StormAudioDiscovery
from uc_intg_stormaudio.entities.media_player import StormAudioMediaPlayer
from uc_intg_stormaudio.entities.number import NumberType, StormAudioNumber
from uc_intg_stormaudio.entities.remote import StormAudioRemote
from uc_intg_stormaudio.entities.select_entity import SelectType, StormAudioSelect
from uc_intg_stormaudio.entities.sensor import SensorType, StormAudioSensor
from uc_intg_stormaudio.entities.switch import StormAudioSwitch, SwitchType
from uc_intg_stormaudio.entities.zone_media_player import StormAudioZoneMediaPlayer
from uc_intg_stormaudio.setup import StormAudioSetupFlow


async def _run() -> None:
    """Start the Remote Two/3 integration driver."""
    BaseIntegrationDriver.configure_logging()

    driver = BaseIntegrationDriver(
        device_class=StormAudioDevice,
        entity_classes=[
            StormAudioMediaPlayer,
            StormAudioRemote,
            lambda _device_config, dev: [
                StormAudioSelect(dev, select_type) for select_type in SelectType
            ],
            lambda _device_config, dev: [
                StormAudioSensor(dev, sensor_type) for sensor_type in SensorType
            ],
            lambda _device_config, dev: [
                StormAudioNumber(dev, number_type) for number_type in NumberType
            ],
            lambda _device_config, dev: [
                StormAudioSwitch(dev, switch_type) for switch_type in SwitchType
            ],
            # One media player per zone persisted from the processor's zone list.
            lambda device_config, dev: [
                StormAudioZoneMediaPlayer(device_config, dev, zone_name, zone_id)
                for zone_name, zone_id in device_config.zones.items()
            ],
        ],
    )

    driver.config_manager = BaseConfigManager(
        get_config_path(driver.api.config_dir_path),
        driver.on_device_added,
        driver.on_device_removed,
        config_class=StormAudioConfig,
    )

    await driver.register_all_device_instances(True)

    discovery = StormAudioDiscovery(timeout=5, service_type="_stormremote._tcp.local.")
    setup_handler = StormAudioSetupFlow.create_handler(
        driver=driver, discovery=discovery
    )
    await driver.api.init("driver.json", setup_handler)
    try:
        await driver.run()
    finally:
        await driver.shutdown()


def main() -> None:
    """Start the entry point in a synchronous fashion."""
    asyncio.run(_run())
