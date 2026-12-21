"""Tests for the commands of the select entities."""

from typing import Any, cast
from unittest.mock import MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.select import Attributes as SelectAttr
from ucapi.select import Commands as SelectCommands
from ucapi.select import States as SelectStates

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates, UpmixerMode
from uc_intg_stormaudio.device_attributes import StormAudioDeviceAttributes
from uc_intg_stormaudio.entities.select_entity import SelectType, StormAudioSelect

PRESETS = {"Movie": 1, "Music": 2, "Night": 3}

SELECT_NAMES = {
    SelectType.AURO_PRESET: "Auro-Matic Preset",
    SelectType.AURO_STRENGTH: "Auro-Matic Strength",
    SelectType.DOLBY_MODE: "Dolby mode",
    SelectType.IMAX_MODE: "IMAX mode",
    SelectType.LOUDNESS: "Loudness",
    SelectType.PRESET: "Preset",
    SelectType.SOUND_MODE: "Sound mode",
    SelectType.STORM_XT: "StormXT",
}


def send_command(
    isp: DeviceUnderTest,
    select_type: SelectType,
    cmd_id: str,
    params: dict[str, Any] | None = None,
) -> StatusCodes:
    select = StormAudioSelect(isp.device, select_type)
    return isp.loop.run_until_complete(select.command(cmd_id, params, websocket=None))


def get_attributes(isp: DeviceUnderTest, select_type: SelectType) -> dict[str, Any]:
    """Return the attributes the select reports for the current device state."""
    select = StormAudioSelect(isp.device, select_type)
    update = MagicMock()
    select.update = update
    isp.loop.run_until_complete(select.sync_state())
    update.assert_called_once()
    return update.call_args.args[0]


def test_every_select_type_is_tested() -> None:
    assert set(SELECT_NAMES) == set(SelectType)


@pytest.mark.parametrize("select_type", list(SelectType))
def test_select_is_set_up_from_the_type(
    isp: DeviceUnderTest, select_type: SelectType
) -> None:
    select = StormAudioSelect(isp.device, select_type)

    assert select.id == f"select.isp.{select_type}"
    assert select.name == {"en": f"ISP Select: {SELECT_NAMES[select_type]}"}
    assert select.attributes == {}


def test_unsupported_select_type_is_rejected(isp: DeviceUnderTest) -> None:
    with pytest.raises(ValueError, match="Unsupported select type: unknown"):
        StormAudioSelect(isp.device, cast(SelectType, "unknown"))


@pytest.mark.parametrize(("auro_strength", "expected_option"), [(7, "7"), (None, None)])
def test_auro_strength_is_reported_while_auro_matic_is_active(
    isp: DeviceUnderTest, auro_strength: int | None, expected_option: str | None
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = UpmixerMode.AURO_MATIC
    isp.attributes.auro_strength = auro_strength

    assert get_attributes(isp, SelectType.AURO_STRENGTH) == {
        SelectAttr.STATE: SelectStates.ON,
        SelectAttr.CURRENT_OPTION: expected_option,
        SelectAttr.OPTIONS: list(range(16)),
    }


def test_auro_strength_is_unavailable_without_auro_matic(
    isp: DeviceUnderTest,
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = UpmixerMode.NATIVE
    isp.attributes.auro_strength = 7

    assert get_attributes(isp, SelectType.AURO_STRENGTH) == {
        SelectAttr.STATE: SelectStates.UNAVAILABLE,
        SelectAttr.CURRENT_OPTION: None,
        SelectAttr.OPTIONS: [],
    }


@pytest.mark.parametrize("upmixer_mode", [UpmixerMode.NATIVE, None])
def test_dolby_mode_is_unavailable_without_the_dolby_upmixer(
    isp: DeviceUnderTest, upmixer_mode: UpmixerMode | None
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = upmixer_mode
    isp.attributes.dolby_mode_id = 2

    assert get_attributes(isp, SelectType.DOLBY_MODE) == {
        SelectAttr.STATE: SelectStates.UNAVAILABLE,
        SelectAttr.CURRENT_OPTION: None,
        SelectAttr.OPTIONS: [],
    }


def test_sound_mode_reports_the_preferred_sound_mode(isp: DeviceUnderTest) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.upmixer_mode_id = UpmixerMode.AURO_MATIC
    isp.attributes.actual_upmixer_mode_id = UpmixerMode.NATIVE

    assert get_attributes(isp, SelectType.SOUND_MODE) == {
        SelectAttr.STATE: SelectStates.ON,
        SelectAttr.CURRENT_OPTION: "Auro-Matic",
        SelectAttr.OPTIONS: isp.attributes.sound_mode_list,
    }


@pytest.mark.parametrize(
    ("imax_mode_id", "expected_option"), [("auto", "Auto"), (None, None)]
)
def test_imax_mode_is_reported_for_imax_streams(
    isp: DeviceUnderTest, imax_mode_id: str | None, expected_option: str | None
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.audio_stream = "DTS:X IMAX"
    isp.attributes.imax_mode_id = imax_mode_id

    assert get_attributes(isp, SelectType.IMAX_MODE) == {
        SelectAttr.STATE: SelectStates.ON,
        SelectAttr.CURRENT_OPTION: expected_option,
        SelectAttr.OPTIONS: ["Off", "On", "Auto"],
    }


@pytest.mark.parametrize("audio_stream", [None, "Dolby Atmos"])
def test_imax_mode_is_unavailable_without_an_imax_stream(
    isp: DeviceUnderTest, audio_stream: str | None
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.audio_stream = audio_stream
    isp.attributes.imax_mode_id = "auto"

    assert get_attributes(isp, SelectType.IMAX_MODE) == {
        SelectAttr.STATE: SelectStates.UNAVAILABLE,
        SelectAttr.CURRENT_OPTION: None,
        SelectAttr.OPTIONS: [],
    }


@pytest.mark.parametrize(
    ("storm_xt_active", "expected_option"), [(True, "On"), (False, "Off")]
)
def test_storm_xt_reports_the_current_setting(
    isp: DeviceUnderTest, storm_xt_active: bool, expected_option: str
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.storm_xt_active = storm_xt_active

    assert get_attributes(isp, SelectType.STORM_XT) == {
        SelectAttr.STATE: SelectStates.ON,
        SelectAttr.CURRENT_OPTION: expected_option,
        SelectAttr.OPTIONS: ["Off", "On"],
    }


LOUDNESS_OPTIONS = ["Off", "Low", "Medium", "Full"]
DOLBY_MODE_OPTIONS = ["Off", "Movie", "Music", "Night"]


@pytest.mark.parametrize(
    ("select_type", "attribute", "mode_id", "expected_option", "expected_options"),
    [
        (SelectType.LOUDNESS, "loudness_mode_id", 2, "Medium", LOUDNESS_OPTIONS),
        (SelectType.LOUDNESS, "loudness_mode_id", None, None, LOUDNESS_OPTIONS),
        (SelectType.DOLBY_MODE, "dolby_mode_id", 3, "Night", DOLBY_MODE_OPTIONS),
        (SelectType.DOLBY_MODE, "dolby_mode_id", None, None, DOLBY_MODE_OPTIONS),
    ],
)
def test_mode_select_reports_the_current_mode(
    isp: DeviceUnderTest,
    select_type: SelectType,
    attribute: str,
    mode_id: int | None,
    expected_option: str | None,
    expected_options: list[str],
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = UpmixerMode.DOLBY_SURROUND
    setattr(isp.attributes, attribute, mode_id)

    assert get_attributes(isp, select_type) == {
        SelectAttr.STATE: SelectStates.ON,
        SelectAttr.CURRENT_OPTION: expected_option,
        SelectAttr.OPTIONS: expected_options,
    }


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
        (14, SelectCommands.SELECT_NEXT, None, [call.auro_strength_x(15)]),
        (15, SelectCommands.SELECT_NEXT, None, []),
        (15, SelectCommands.SELECT_NEXT, {"cycle": False}, []),
        (15, SelectCommands.SELECT_NEXT, {"cycle": True}, [call.auro_strength_x(0)]),
        (None, SelectCommands.SELECT_NEXT, None, []),
        (99, SelectCommands.SELECT_NEXT, None, []),
        (7, SelectCommands.SELECT_PREVIOUS, None, [call.auro_strength_x(6)]),
        (1, SelectCommands.SELECT_PREVIOUS, None, [call.auro_strength_x(0)]),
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
    ("current", "cmd_id", "params", "expected_calls"),
    [
        (
            1,
            SelectCommands.SELECT_OPTION,
            {"option": "Full"},
            [call.loudness_x("Full")],
        ),
        (1, SelectCommands.SELECT_NEXT, None, [call.loudness_x("Medium")]),
        (3, SelectCommands.SELECT_NEXT, {"cycle": True}, [call.loudness_x("Off")]),
        (1, SelectCommands.SELECT_PREVIOUS, None, [call.loudness_x("Off")]),
    ],
)
def test_loudness_navigation(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: int,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_calls: list[Any],
) -> None:
    isp.attributes.loudness_mode_id = current

    status = send_command(isp, SelectType.LOUDNESS, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == expected_calls


@pytest.mark.parametrize(
    ("current", "cmd_id", "params", "expected_calls"),
    [
        (
            0,
            SelectCommands.SELECT_OPTION,
            {"option": "Night"},
            [call.dolby_mode_x("Night")],
        ),
        (1, SelectCommands.SELECT_NEXT, None, [call.dolby_mode_x("Music")]),
        (3, SelectCommands.SELECT_NEXT, {"cycle": True}, [call.dolby_mode_x("Off")]),
        (1, SelectCommands.SELECT_PREVIOUS, None, [call.dolby_mode_x("Off")]),
    ],
)
def test_dolby_mode_navigation(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: int,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_calls: list[Any],
) -> None:
    isp.attributes.dolby_mode_id = current

    status = send_command(isp, SelectType.DOLBY_MODE, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == expected_calls


@pytest.mark.parametrize(
    ("current", "cmd_id", "params", "expected_calls"),
    [
        (
            "off",
            SelectCommands.SELECT_OPTION,
            {"option": "Auto"},
            [call.imax_mode_x("Auto")],
        ),
        ("off", SelectCommands.SELECT_NEXT, None, [call.imax_mode_x("On")]),
        (
            "auto",
            SelectCommands.SELECT_NEXT,
            {"cycle": True},
            [call.imax_mode_x("Off")],
        ),
        ("auto", SelectCommands.SELECT_PREVIOUS, None, [call.imax_mode_x("On")]),
    ],
)
def test_imax_mode_navigation(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: str,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_calls: list[Any],
) -> None:
    isp.attributes.imax_mode_id = current

    status = send_command(isp, SelectType.IMAX_MODE, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == expected_calls


@pytest.mark.parametrize(
    ("current", "cmd_id", "params", "expected_calls"),
    [
        (
            False,
            SelectCommands.SELECT_OPTION,
            {"option": "On"},
            [call.storm_xt_x("On")],
        ),
        (False, SelectCommands.SELECT_NEXT, None, [call.storm_xt_x("On")]),
        (True, SelectCommands.SELECT_NEXT, None, []),
        (True, SelectCommands.SELECT_NEXT, {"cycle": True}, [call.storm_xt_x("Off")]),
        (True, SelectCommands.SELECT_PREVIOUS, None, [call.storm_xt_x("Off")]),
    ],
)
def test_storm_xt_navigation(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: bool,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_calls: list[Any],
) -> None:
    isp.attributes.storm_xt_active = current

    status = send_command(isp, SelectType.STORM_XT, cmd_id, params)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == expected_calls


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
