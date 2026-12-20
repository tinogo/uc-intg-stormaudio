"""Tests for the commands of a zone of the StormAudio processor."""

from collections.abc import Callable, Coroutine
from typing import Any
from unittest.mock import MagicMock, call

import pytest

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates, ZoneSimpleCommands
from uc_intg_stormaudio.device_attributes import ZoneAttributes
from uc_intg_stormaudio.zone import StormAudioZone

type ZoneCommand = Callable[[StormAudioZone], Coroutine[Any, Any, None]]


@pytest.fixture
def zone(isp: DeviceUnderTest) -> StormAudioZone:
    isp.attributes.zones[2] = ZoneAttributes(
        name="Zone2", bass=4, treble=-4, profiles={"Downmix": 11}
    )
    return StormAudioZone(isp.device, 2)


def run(isp: DeviceUnderTest, zone: StormAudioZone, command: ZoneCommand) -> None:
    isp.loop.run_until_complete(command(zone))


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (lambda zone: zone.volume_x(45), "ssp.zones.volume.[2, -55]"),
        (lambda zone: zone.volume_x(120), "ssp.zones.volume.[2, 0]"),
        (lambda zone: zone.volume_x(-5), "ssp.zones.volume.[2, -100]"),
        (lambda zone: zone.volume_up(), "ssp.zones.volume.up.[2]"),
        (lambda zone: zone.volume_down(), "ssp.zones.volume.down.[2]"),
        (lambda zone: zone.mute_on(), "ssp.zones.mute.[2, 1]"),
        (lambda zone: zone.mute_off(), "ssp.zones.mute.[2, 0]"),
        (lambda zone: zone.mute_toggle(), "ssp.zones.mute.toggle.[2]"),
        (lambda zone: zone.eq_on(), "ssp.zones.eq.[2, 1]"),
        (lambda zone: zone.eq_off(), "ssp.zones.eq.[2, 0]"),
        (lambda zone: zone.eq_toggle(), "ssp.zones.eq.toggle.[2]"),
        (lambda zone: zone.loudness_x(3), "ssp.zones.loudness.[2, 3]"),
        (lambda zone: zone.bass_x(9), "ssp.zones.bass.[2, 6]"),
        (lambda zone: zone.bass_up(), "ssp.zones.bass.[2, 5]"),
        (lambda zone: zone.bass_down(), "ssp.zones.bass.[2, 3]"),
        (lambda zone: zone.bass_reset(), "ssp.zones.bass.[2, 0]"),
        (lambda zone: zone.treble_x(-9), "ssp.zones.treble.[2, -6]"),
        (lambda zone: zone.treble_up(), "ssp.zones.treble.[2, -3]"),
        (lambda zone: zone.treble_down(), "ssp.zones.treble.[2, -5]"),
        (lambda zone: zone.treble_reset(), "ssp.zones.treble.[2, 0]"),
        (lambda zone: zone.zone2_source_on(), "ssp.zones.useZone2.[2, 1]"),
        (lambda zone: zone.zone2_source_off(), "ssp.zones.useZone2.[2, 0]"),
        (lambda zone: zone.zone2_source_toggle(), "ssp.zones.useZone2.toggle.[2]"),
        (lambda zone: zone.profile_x("Downmix"), "ssp.zones.profiles.[2, 11]"),
    ],
)
def test_zone_command_is_sent(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    zone: StormAudioZone,
    command: ZoneCommand,
    expected: str,
) -> None:
    run(isp, zone, command)

    assert device_calls.mock_calls == [call.custom_command(expected)]


@pytest.mark.parametrize(
    "command",
    [
        lambda zone: zone.loudness_x(4),
        lambda zone: zone.profile_x("Unknown"),
    ],
)
def test_invalid_zone_command_is_not_sent(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    zone: StormAudioZone,
    command: ZoneCommand,
) -> None:
    run(isp, zone, command)

    assert device_calls.mock_calls == []


@pytest.mark.parametrize(
    "command",
    [
        lambda zone: zone.bass_up(),
        lambda zone: zone.bass_down(),
        lambda zone: zone.treble_up(),
        lambda zone: zone.treble_down(),
        lambda zone: zone.profile_x("Downmix"),
    ],
)
def test_relative_commands_need_the_zone_state(
    isp: DeviceUnderTest, device_calls: MagicMock, command: ZoneCommand
) -> None:
    run(isp, StormAudioZone(isp.device, 9), command)

    assert device_calls.mock_calls == []


def test_zone_state_is_the_processor_state(
    isp: DeviceUnderTest, zone: StormAudioZone
) -> None:
    isp.attributes.state = StormAudioStates.ON

    assert zone.state == StormAudioStates.ON
    assert zone.attributes is isp.attributes.zones[2]


@pytest.mark.parametrize(
    ("simple_command", "expected"),
    [
        (ZoneSimpleCommands.VOLUME_UP, "ssp.zones.volume.up.[2]"),
        (ZoneSimpleCommands.VOLUME_DOWN, "ssp.zones.volume.down.[2]"),
        (ZoneSimpleCommands.MUTE_ON, "ssp.zones.mute.[2, 1]"),
        (ZoneSimpleCommands.MUTE_OFF, "ssp.zones.mute.[2, 0]"),
        (ZoneSimpleCommands.MUTE_TOGGLE, "ssp.zones.mute.toggle.[2]"),
        (ZoneSimpleCommands.EQ_ON, "ssp.zones.eq.[2, 1]"),
        (ZoneSimpleCommands.EQ_OFF, "ssp.zones.eq.[2, 0]"),
        (ZoneSimpleCommands.EQ_TOGGLE, "ssp.zones.eq.toggle.[2]"),
        (ZoneSimpleCommands.LOUDNESS_OFF, "ssp.zones.loudness.[2, 0]"),
        (ZoneSimpleCommands.LOUDNESS_LOW, "ssp.zones.loudness.[2, 1]"),
        (ZoneSimpleCommands.LOUDNESS_MEDIUM, "ssp.zones.loudness.[2, 2]"),
        (ZoneSimpleCommands.LOUDNESS_FULL, "ssp.zones.loudness.[2, 3]"),
        (ZoneSimpleCommands.BASS_UP, "ssp.zones.bass.[2, 5]"),
        (ZoneSimpleCommands.BASS_DOWN, "ssp.zones.bass.[2, 3]"),
        (ZoneSimpleCommands.BASS_RESET, "ssp.zones.bass.[2, 0]"),
        (ZoneSimpleCommands.TREBLE_UP, "ssp.zones.treble.[2, -3]"),
        (ZoneSimpleCommands.TREBLE_DOWN, "ssp.zones.treble.[2, -5]"),
        (ZoneSimpleCommands.TREBLE_RESET, "ssp.zones.treble.[2, 0]"),
        (ZoneSimpleCommands.ZONE2_SOURCE_ON, "ssp.zones.useZone2.[2, 1]"),
        (ZoneSimpleCommands.ZONE2_SOURCE_OFF, "ssp.zones.useZone2.[2, 0]"),
        (ZoneSimpleCommands.ZONE2_SOURCE_TOGGLE, "ssp.zones.useZone2.toggle.[2]"),
    ],
)
def test_simple_command_sends_the_zone_command(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    zone: StormAudioZone,
    simple_command: ZoneSimpleCommands,
    expected: str,
) -> None:
    isp.loop.run_until_complete(zone.simple_command_map()[simple_command]())

    assert device_calls.mock_calls == [call.custom_command(expected)]


def test_every_simple_command_is_mapped(zone: StormAudioZone) -> None:
    assert set(zone.simple_command_map()) == set(ZoneSimpleCommands)
