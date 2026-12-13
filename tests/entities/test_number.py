"""Tests for the number entities."""

from typing import Any, cast
from unittest.mock import MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.number import Attributes as NumberAttr
from ucapi.number import Commands, DeviceClasses, Features, Options
from ucapi.number import States as NumberStates

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates, UpmixerMode
from uc_intg_stormaudio.entities.number import NumberType, StormAudioNumber

# Number type -> (name, device attribute, device setter)
NUMBER_TYPES = {
    NumberType.AURO_STRENGTH: (
        "Auro-Matic Strength",
        "auro_strength",
        "auro_strength_x",
    ),
    NumberType.BASS: ("Bass", "bass", "bass_x"),
    NumberType.BRIGHTNESS: ("Brightness", "brightness", "brightness_x"),
    NumberType.CENTER_ENHANCE: (
        "Center enhance",
        "center_enhance",
        "center_enhance_x",
    ),
    NumberType.LFE_ENHANCE: ("LFE enhance", "lfe_enhance", "lfe_enhance_x"),
    NumberType.SURROUND_ENHANCE: (
        "Surround enhance",
        "surround_enhance",
        "surround_enhance_x",
    ),
    NumberType.TREBLE: ("Treble", "treble", "treble_x"),
}


def send_command(
    isp: DeviceUnderTest,
    cmd_id: str,
    params: dict[str, Any] | None = None,
    number_type: NumberType = NumberType.BASS,
) -> StatusCodes:
    number = StormAudioNumber(isp.device, number_type)
    return isp.loop.run_until_complete(number.command(cmd_id, params, websocket=None))


def test_every_number_type_is_tested() -> None:
    assert set(NUMBER_TYPES) == set(NumberType)


@pytest.mark.parametrize("number_type", list(NumberType))
def test_number_is_set_up_from_the_type(
    isp: DeviceUnderTest, number_type: NumberType
) -> None:
    number = StormAudioNumber(isp.device, number_type)
    is_auro_strength = number_type == NumberType.AURO_STRENGTH

    assert number.id == f"number.isp.{number_type}"
    assert number.name == {"en": f"ISP Number: {NUMBER_TYPES[number_type][0]}"}
    assert number.features == [Features.VALUE]
    assert number.device_class == (
        None if is_auro_strength else DeviceClasses.AUDIO_LEVEL
    )
    assert number.options == {
        Options.MIN: 0 if is_auro_strength else -6,
        Options.MAX: 15 if is_auro_strength else 6,
        Options.STEP: 1,
        Options.DECIMALS: 0,
        Options.READABLE: True,
    }
    assert number.attributes == {}


def test_unsupported_number_type_is_rejected(isp: DeviceUnderTest) -> None:
    with pytest.raises(ValueError, match="Unsupported number type: unknown"):
        StormAudioNumber(isp.device, cast(NumberType, "unknown"))


@pytest.mark.parametrize("number_type", list(NumberType))
def test_number_type_reads_and_sets_its_own_value(
    isp: DeviceUnderTest, device_calls: MagicMock, number_type: NumberType
) -> None:
    _, attribute, setter = NUMBER_TYPES[number_type]
    setattr(isp.attributes, attribute, 2)

    assert send_command(isp, Commands.INCREMENT, None, number_type) == StatusCodes.OK
    assert device_calls.mock_calls == [getattr(call, setter)(3)]


@pytest.mark.parametrize(
    ("current", "cmd_id", "params", "expected_value"),
    [
        (0, Commands.SET_VALUE, {"value": 3}, 3),
        (0, Commands.SET_VALUE, {"value": "-2"}, -2),
        (0, Commands.SET_VALUE, {"value": 2.7}, 2),
        (0, Commands.SET_VALUE, {"value": 6}, 6),
        (0, Commands.SET_VALUE, {"value": 7}, 6),
        (0, Commands.SET_VALUE, {"value": -6}, -6),
        (0, Commands.SET_VALUE, {"value": -7}, -6),
        (2, Commands.INCREMENT, None, 3),
        (2, Commands.INCREMENT, {"step": 2}, 4),
        (6, Commands.INCREMENT, None, 6),
        (2, Commands.DECREMENT, None, 1),
        (2, Commands.DECREMENT, {"step": "3"}, -1),
        (-6, Commands.DECREMENT, None, -6),
    ],
)
def test_command_sets_the_value(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: int,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_value: int,
) -> None:
    isp.attributes.bass = current

    assert send_command(isp, cmd_id, params) == StatusCodes.OK
    assert device_calls.mock_calls == [call.bass_x(expected_value)]


@pytest.mark.parametrize(
    ("cmd_id", "params"),
    [
        (Commands.SET_VALUE, None),
        (Commands.SET_VALUE, {"value": "loud"}),
        (Commands.SET_VALUE, {"value": None}),
        (Commands.INCREMENT, {"step": "big"}),
        (Commands.DECREMENT, {"step": None}),
    ],
)
def test_invalid_command_is_a_bad_request(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    cmd_id: str,
    params: dict[str, Any] | None,
) -> None:
    assert send_command(isp, cmd_id, params) == StatusCodes.BAD_REQUEST
    assert device_calls.mock_calls == []


def test_unknown_command_is_not_implemented(
    isp: DeviceUnderTest, device_calls: MagicMock
) -> None:
    assert send_command(isp, "UNKNOWN") == StatusCodes.NOT_IMPLEMENTED
    assert device_calls.mock_calls == []


@pytest.mark.parametrize(
    ("device_state", "expected_state", "expected_value"),
    [
        (StormAudioStates.ON, NumberStates.ON, -3),
        (StormAudioStates.OFF, NumberStates.UNAVAILABLE, None),
        (StormAudioStates.UNAVAILABLE, NumberStates.UNAVAILABLE, None),
        (StormAudioStates.UNKNOWN, NumberStates.UNKNOWN, None),
    ],
)
def test_sync_state_updates_the_state_and_value(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    device_state: StormAudioStates,
    expected_state: NumberStates,
    expected_value: int | None,
) -> None:
    number = StormAudioNumber(isp.device, NumberType.BASS)
    update = MagicMock()
    monkeypatch.setattr(number, "update", update)
    isp.attributes.state = device_state
    isp.attributes.bass = -3

    isp.loop.run_until_complete(number.sync_state())

    assert number.map_entity_states(device_state) == expected_state
    update.assert_called_once_with(
        {NumberAttr.STATE: expected_state, NumberAttr.VALUE: expected_value}
    )


@pytest.mark.parametrize(
    ("current", "cmd_id", "params", "expected_value"),
    [
        (7, Commands.SET_VALUE, {"value": 16}, 15),
        (7, Commands.SET_VALUE, {"value": -1}, 0),
        (15, Commands.INCREMENT, None, 15),
        (0, Commands.DECREMENT, None, 0),
        (None, Commands.INCREMENT, None, 1),
    ],
)
def test_auro_strength_stays_in_its_range(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    current: int | None,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_value: int,
) -> None:
    isp.attributes.auro_strength = current

    status = send_command(isp, cmd_id, params, NumberType.AURO_STRENGTH)

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == [call.auro_strength_x(expected_value)]


@pytest.mark.parametrize(
    ("upmixer_mode", "expected_state", "expected_value"),
    [
        (UpmixerMode.AURO_MATIC, NumberStates.ON, 7),
        (UpmixerMode.DOLBY_SURROUND, NumberStates.UNAVAILABLE, None),
        (None, NumberStates.UNAVAILABLE, None),
    ],
)
def test_auro_strength_is_only_available_with_the_auro_matic_upmixer(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    upmixer_mode: UpmixerMode | None,
    expected_state: NumberStates,
    expected_value: int | None,
) -> None:
    number = StormAudioNumber(isp.device, NumberType.AURO_STRENGTH)
    update = MagicMock()
    monkeypatch.setattr(number, "update", update)
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = upmixer_mode
    isp.attributes.auro_strength = 7

    isp.loop.run_until_complete(number.sync_state())

    update.assert_called_once_with(
        {NumberAttr.STATE: expected_state, NumberAttr.VALUE: expected_value}
    )
