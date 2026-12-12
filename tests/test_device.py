"""Tests for parsing the response messages of a StormAudio device."""

import asyncio
from collections.abc import Iterator
from typing import NamedTuple
from unittest.mock import MagicMock

import pytest

from uc_intg_stormaudio.config import StormAudioConfig
from uc_intg_stormaudio.const import StormAudioStates
from uc_intg_stormaudio.device import StormAudioDevice
from uc_intg_stormaudio.device_attributes import StormAudioDeviceAttributes


class DeviceUnderTest(NamedTuple):
    device: StormAudioDevice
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
    yield DeviceUnderTest(device, push_update, update_config)
    loop.close()


def test_volume_is_converted_to_an_absolute_scale(isp: DeviceUnderTest) -> None:
    isp.handle("ssp.vol.[-55.0]")

    assert isp.attributes.volume == 45
    isp.push_update.assert_called_once()


@pytest.mark.parametrize(
    ("message", "expected_state"),
    [
        ("ssp.procstate.[0]", StormAudioStates.OFF),
        ("ssp.procstate.[1]", StormAudioStates.OFF),
        ("ssp.procstate.[2]", StormAudioStates.ON),
    ],
)
def test_processor_state(
    isp: DeviceUnderTest, message: str, expected_state: StormAudioStates
) -> None:
    isp.handle(message)

    assert isp.device.state == expected_state


def test_hdmi_outputs_are_tracked_separately(isp: DeviceUnderTest) -> None:
    isp.handle(
        'ssp.hdmi1.input.["HDMI 1"]',
        'ssp.hdmi2.input.["HDMI 3"]',
        'ssp.hdmi2.hdr.["HDR10"]',
    )

    assert isp.attributes.hdmi_1.input_name == "HDMI 1"
    assert isp.attributes.hdmi_2.input_name == "HDMI 3"
    assert isp.attributes.hdmi_2.hdr == "HDR10"
    assert isp.attributes.hdmi_1.hdr is None


def test_input_list_is_collected_and_persisted(isp: DeviceUnderTest) -> None:
    isp.attributes.sources = {"Old": 99}

    isp.handle(
        "ssp.input.start",
        'ssp.input.list.["BD-Player", 1, 1, 1, 0, 0, 0.0, 0]',
        'ssp.input.list.["My "Best" TV", 8, 0, 23, 0, 0, 0.0, 0]',
    )
    isp.push_update.assert_not_called()

    isp.handle("ssp.input.end", "ssp.input.[8]")

    expected_sources = {"BD-Player": 1, 'My "Best" TV': 8}
    assert isp.attributes.sources == expected_sources
    isp.update_config.assert_called_once_with(sources=expected_sources)
    assert isp.attributes.source == 'My "Best" TV'


def test_custom_preset_state_does_not_change_the_preset(
    isp: DeviceUnderTest,
) -> None:
    isp.handle("ssp.preset.[247]", "ssp.preset.custom.off")

    assert isp.attributes.preset_id == 247


@pytest.mark.parametrize(
    "message", ["ssp.unknown.[1]", "ssp.inputZone2.[0]", "ssp.dim.off", ""]
)
def test_unknown_messages_are_ignored(isp: DeviceUnderTest, message: str) -> None:
    isp.handle(message)

    isp.push_update.assert_not_called()
