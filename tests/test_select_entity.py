"""Tests for the commands of the select entities."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.select import Commands as SelectCommands

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.device_attributes import StormAudioDeviceAttributes
from uc_intg_stormaudio.select_entity import SelectType, StormAudioSelect

DEVICE_METHODS = [
    "auro_strength_x",
    "preset_next",
    "preset_prev",
    "preset_x",
    "select_sound_mode",
]

PRESETS = {"Movie": 1, "Music": 2, "Night": 3}


@pytest.fixture
def device_calls(isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Replace the device methods called by the selects and record their calls."""
    recorder = MagicMock()
    for name in DEVICE_METHODS:
        method = AsyncMock()
        recorder.attach_mock(method, name)
        monkeypatch.setattr(isp.device, name, method)
    return recorder


def send_command(
    isp: DeviceUnderTest,
    select_type: SelectType,
    cmd_id: str,
    params: dict[str, Any] | None = None,
) -> StatusCodes:
    select = StormAudioSelect(isp.device, select_type)
    return isp.loop.run_until_complete(select.handle_command(select, cmd_id, params))


@pytest.mark.parametrize(
    ("current", "cmd_id", "params", "expected_calls"),
    [
        (7, SelectCommands.SELECT_OPTION, {"option": "3"}, [call.auro_strength_x(3)]),
        (7, SelectCommands.SELECT_OPTION, {"option": 3}, [call.auro_strength_x(3)]),
        (7, SelectCommands.SELECT_OPTION, {"option": "loud"}, []),
        (7, SelectCommands.SELECT_OPTION, {"option": True}, []),
        (7, SelectCommands.SELECT_OPTION, None, []),
        (7, SelectCommands.SELECT_FIRST, None, [call.auro_strength_x(0)]),
        (7, SelectCommands.SELECT_LAST, None, [call.auro_strength_x(15)]),
        (7, SelectCommands.SELECT_NEXT, None, [call.auro_strength_x(8)]),
        (15, SelectCommands.SELECT_NEXT, None, []),
        (15, SelectCommands.SELECT_NEXT, {"cycle": False}, []),
        (15, SelectCommands.SELECT_NEXT, {"cycle": True}, [call.auro_strength_x(0)]),
        (None, SelectCommands.SELECT_NEXT, None, []),
        (99, SelectCommands.SELECT_NEXT, None, []),
        (7, SelectCommands.SELECT_PREVIOUS, None, [call.auro_strength_x(6)]),
        (0, SelectCommands.SELECT_PREVIOUS, None, []),
        (
            0,
            SelectCommands.SELECT_PREVIOUS,
            {"cycle": True},
            [call.auro_strength_x(15)],
        ),
        (None, SelectCommands.SELECT_PREVIOUS, None, []),
    ],
)
def test_list_navigation(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: int | None,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_calls: list[Any],
) -> None:
    isp.attributes.auro_strength = current

    status = send_command(isp, SelectType.AURO_STRENGTH, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == expected_calls


@pytest.mark.parametrize(
    ("cmd_id", "params"),
    [
        (SelectCommands.SELECT_OPTION, {"option": "3"}),
        (SelectCommands.SELECT_FIRST, None),
        (SelectCommands.SELECT_LAST, None),
        (SelectCommands.SELECT_NEXT, {"cycle": True}),
        (SelectCommands.SELECT_PREVIOUS, {"cycle": True}),
    ],
)
def test_list_navigation_without_options_does_nothing(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    cmd_id: str,
    params: dict[str, Any] | None,
) -> None:
    monkeypatch.setattr(StormAudioDeviceAttributes, "auro_strength_list", [])
    isp.attributes.auro_strength = 3

    status = send_command(isp, SelectType.AURO_STRENGTH, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == []


def test_list_navigation_with_text_options(
    isp: DeviceUnderTest, device_calls: MagicMock
) -> None:
    sound_mode = isp.attributes.sound_mode_list[-1]

    status = send_command(
        isp, SelectType.SOUND_MODE, SelectCommands.SELECT_OPTION, {"option": sound_mode}
    )

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == [call.select_sound_mode(sound_mode)]


@pytest.mark.parametrize(
    ("presets", "cmd_id", "params", "expected_calls"),
    [
        (
            PRESETS,
            SelectCommands.SELECT_OPTION,
            {"option": "Night"},
            [call.preset_x("Night")],
        ),
        (PRESETS, SelectCommands.SELECT_OPTION, {"option": 3}, []),
        (PRESETS, SelectCommands.SELECT_FIRST, None, [call.preset_x("Movie")]),
        (PRESETS, SelectCommands.SELECT_LAST, None, [call.preset_x("Night")]),
        (PRESETS, SelectCommands.SELECT_NEXT, None, [call.preset_next()]),
        (PRESETS, SelectCommands.SELECT_NEXT, {"cycle": True}, [call.preset_next()]),
        (PRESETS, SelectCommands.SELECT_PREVIOUS, None, [call.preset_prev()]),
        (
            {},
            SelectCommands.SELECT_OPTION,
            {"option": "Night"},
            [call.preset_x("Night")],
        ),
        ({}, SelectCommands.SELECT_FIRST, None, []),
        ({}, SelectCommands.SELECT_LAST, None, []),
        ({}, SelectCommands.SELECT_NEXT, None, [call.preset_next()]),
        ({}, SelectCommands.SELECT_PREVIOUS, None, [call.preset_prev()]),
    ],
)
def test_device_navigation(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    presets: dict[str, int],
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_calls: list[Any],
) -> None:
    isp.attributes.presets = dict(presets)
    isp.attributes.preset_id = presets.get("Night")

    status = send_command(isp, SelectType.PRESET, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == expected_calls


@pytest.mark.parametrize("select_type", [SelectType.AURO_STRENGTH, SelectType.PRESET])
def test_unknown_command_is_not_implemented(
    isp: DeviceUnderTest, device_calls: MagicMock, select_type: SelectType
) -> None:
    status = send_command(isp, select_type, "select_random")

    assert status == StatusCodes.NOT_IMPLEMENTED
    assert device_calls.mock_calls == []
