"""Helpers shared by the tests."""

import asyncio
from typing import NamedTuple
from unittest.mock import MagicMock

from uc_intg_stormaudio.device import StormAudioDevice
from uc_intg_stormaudio.device_attributes import StormAudioDeviceAttributes


class DeviceUnderTest(NamedTuple):
    device: StormAudioDevice
    loop: asyncio.AbstractEventLoop
    push_update: MagicMock
    update_config: MagicMock

    @property
    def attributes(self) -> StormAudioDeviceAttributes:
        return self.device.device_attributes

    def handle(self, *messages: str) -> None:
        for message in messages:
            self.device._handle_message(message)
