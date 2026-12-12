"""Shared fixtures for the tests."""

import asyncio
from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.config import StormAudioConfig
from uc_intg_stormaudio.device import StormAudioDevice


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
