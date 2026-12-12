"""Shared fixtures for the tests."""

import asyncio
from collections.abc import Iterator
from typing import NamedTuple
from unittest.mock import MagicMock

import pytest

from uc_intg_stormaudio.config import StormAudioConfig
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


@pytest.fixture
def isp(monkeypatch: pytest.MonkeyPatch) -> Iterator[DeviceUnderTest]:
    loop = asyncio.new_event_loop()
    device = StormAudioDevice(
        StormAudioConfig(identifier="isp", name="ISP", address="127.0.0.1"),
        loop=loop,
    )
    push_update = MagicMock()
    update_config = MagicMock()
    monkeypatch.setattr(device, "push_update", push_update)
    monkeypatch.setattr(device, "update_config", update_config)
    yield DeviceUnderTest(device, loop, push_update, update_config)
    loop.close()
