"""Shared fixtures for the tests."""

import asyncio
import inspect
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.config import StormAudioConfig
from uc_intg_stormaudio.device import StormAudioDevice


@pytest.fixture
def isp(monkeypatch: pytest.MonkeyPatch) -> Iterator[DeviceUnderTest]:
    loop = asyncio.new_event_loop()
    try:
        device = StormAudioDevice(
            StormAudioConfig(identifier="isp", name="ISP", address="127.0.0.1"),
            loop=loop,
        )
        push_update = MagicMock()
        update_config = MagicMock()
        monkeypatch.setattr(device, "push_update", push_update)
        monkeypatch.setattr(device, "update_config", update_config)
        yield DeviceUnderTest(device, loop, push_update, update_config)
    finally:
        loop.close()


@pytest.fixture
def device_calls(isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Replace the public device commands and record their calls."""
    recorder = MagicMock()
    for name, method in vars(StormAudioDevice).items():
        # mutmut adds a copy of each method per mutant, with non-ASCII names.
        is_command = name.isascii() and not name.startswith("_")
        if not is_command or not inspect.iscoroutinefunction(method):
            continue
        mock = AsyncMock()
        recorder.attach_mock(mock, name)
        monkeypatch.setattr(isp.device, name, mock)
    return recorder
