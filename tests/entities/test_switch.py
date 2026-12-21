"""Tests for the switch entities."""

from typing import cast
from unittest.mock import MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.switch import Attributes as SwitchAttr
from ucapi.switch import Commands, DeviceClasses, Features, Options
from ucapi.switch import States as SwitchStates

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates, UpmixerMode
from uc_intg_stormaudio.entities.switch import StormAudioSwitch, SwitchType

# Switch type -> (name, device attribute, device command prefix)
SWITCH_TYPES = {
    SwitchType.DOLBY_CENTER_SPREAD: (
        "Dolby Center Spread",
        "dolby_center_spread",
        "dolby_center_spread",
    ),
    SwitchType.DOLBY_VIRTUALIZER: (
        "Dolby Virtualizer",
        "dolby_virtualizer",
        "dolby_virtualizer",
    ),
    SwitchType.DTS_DIALOG_NORM: (
        "DTS Dialog Normalization",
        "dts_dialog_norm",
        "dts_dialog_norm",
    ),
    SwitchType.STORM_XT: ("StormXT", "storm_xt_active", "storm_xt"),
}


def send_command(
    isp: DeviceUnderTest, switch_type: SwitchType, cmd_id: str
) -> StatusCodes:
    switch = StormAudioSwitch(isp.device, switch_type)
    return isp.loop.run_until_complete(switch.command(cmd_id, None, websocket=None))


def sync_state(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch, switch_type: SwitchType
) -> MagicMock:
    switch = StormAudioSwitch(isp.device, switch_type)
    update = MagicMock()
    monkeypatch.setattr(switch, "update", update)
    isp.loop.run_until_complete(switch.sync_state())
    return update


def test_every_switch_type_is_tested() -> None:
    assert set(SWITCH_TYPES) == set(SwitchType)


@pytest.mark.parametrize("switch_type", list(SwitchType))
def test_switch_is_set_up_from_the_type(
    isp: DeviceUnderTest, switch_type: SwitchType
) -> None:
    switch = StormAudioSwitch(isp.device, switch_type)

    assert switch.id == f"switch.isp.{switch_type}"
    assert switch.name == {"en": f"ISP Switch: {SWITCH_TYPES[switch_type][0]}"}
    assert switch.features == [Features.ON_OFF, Features.TOGGLE]
    assert switch.device_class == DeviceClasses.SWITCH
    assert switch.options == {Options.READABLE: True}
    assert switch.attributes == {}


def test_unsupported_switch_type_is_rejected(isp: DeviceUnderTest) -> None:
    with pytest.raises(ValueError, match="Unsupported switch type: unknown"):
        StormAudioSwitch(isp.device, cast(SwitchType, "unknown"))


@pytest.mark.parametrize("switch_type", list(SwitchType))
@pytest.mark.parametrize(
    ("cmd_id", "suffix"),
    [(Commands.ON, "on"), (Commands.OFF, "off"), (Commands.TOGGLE, "toggle")],
)
def test_command_calls_the_device_command(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    switch_type: SwitchType,
    cmd_id: str,
    suffix: str,
) -> None:
    method = f"{SWITCH_TYPES[switch_type][2]}_{suffix}"

    assert send_command(isp, switch_type, cmd_id) == StatusCodes.OK
    assert device_calls.mock_calls == [getattr(call, method)()]


def test_unknown_command_is_not_implemented(
    isp: DeviceUnderTest, device_calls: MagicMock
) -> None:
    status = send_command(isp, SwitchType.DOLBY_VIRTUALIZER, "UNKNOWN")

    assert status == StatusCodes.NOT_IMPLEMENTED
    assert device_calls.mock_calls == []


@pytest.mark.parametrize("switch_type", list(SwitchType))
@pytest.mark.parametrize(
    ("device_state", "value", "expected_state"),
    [
        (StormAudioStates.ON, True, SwitchStates.ON),
        (StormAudioStates.ON, False, SwitchStates.OFF),
        (StormAudioStates.OFF, True, SwitchStates.UNAVAILABLE),
        (StormAudioStates.UNAVAILABLE, True, SwitchStates.UNAVAILABLE),
        (StormAudioStates.UNKNOWN, False, SwitchStates.UNKNOWN),
    ],
)
def test_sync_state_reflects_the_device_and_switch_state(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    switch_type: SwitchType,
    device_state: StormAudioStates,
    value: bool,
    expected_state: SwitchStates,
) -> None:
    isp.attributes.state = device_state
    isp.attributes.actual_upmixer_mode_id = UpmixerMode.DOLBY_SURROUND
    isp.attributes.audio_stream = "DTS:X"
    setattr(isp.attributes, SWITCH_TYPES[switch_type][1], value)

    update = sync_state(isp, monkeypatch, switch_type)

    update.assert_called_once_with({SwitchAttr.STATE: expected_state})


@pytest.mark.parametrize(
    ("device_state", "expected_state"),
    [
        (StormAudioStates.ON, SwitchStates.ON),
        (StormAudioStates.OFF, SwitchStates.UNAVAILABLE),
        (StormAudioStates.UNAVAILABLE, SwitchStates.UNAVAILABLE),
        (StormAudioStates.UNKNOWN, SwitchStates.UNKNOWN),
    ],
)
def test_device_state_is_mapped_to_the_switch_state(
    isp: DeviceUnderTest,
    device_state: StormAudioStates,
    expected_state: SwitchStates,
) -> None:
    switch = StormAudioSwitch(isp.device, SwitchType.DOLBY_VIRTUALIZER)

    assert switch.map_entity_states(device_state) == expected_state


@pytest.mark.parametrize(
    ("switch_type", "upmixer_mode", "expected_state"),
    [
        (SwitchType.DOLBY_CENTER_SPREAD, UpmixerMode.DOLBY_SURROUND, SwitchStates.ON),
        (
            SwitchType.DOLBY_CENTER_SPREAD,
            UpmixerMode.AURO_MATIC,
            SwitchStates.UNAVAILABLE,
        ),
        (SwitchType.DOLBY_CENTER_SPREAD, None, SwitchStates.UNAVAILABLE),
        (SwitchType.DOLBY_VIRTUALIZER, UpmixerMode.DOLBY_SURROUND, SwitchStates.ON),
        (
            SwitchType.DOLBY_VIRTUALIZER,
            UpmixerMode.AURO_MATIC,
            SwitchStates.UNAVAILABLE,
        ),
        (SwitchType.DOLBY_VIRTUALIZER, None, SwitchStates.UNAVAILABLE),
    ],
)
def test_dolby_switches_are_only_available_with_the_dolby_upmixer(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    switch_type: SwitchType,
    upmixer_mode: UpmixerMode | None,
    expected_state: SwitchStates,
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = upmixer_mode
    setattr(isp.attributes, SWITCH_TYPES[switch_type][1], True)

    update = sync_state(isp, monkeypatch, switch_type)

    update.assert_called_once_with({SwitchAttr.STATE: expected_state})


@pytest.mark.parametrize(
    ("audio_stream", "expected_state"),
    [
        ("DTS:X", SwitchStates.ON),
        ("DTS:X IMAX", SwitchStates.ON),
        ("IMAX", SwitchStates.ON),
        ("Dolby Atmos", SwitchStates.UNAVAILABLE),
        (None, SwitchStates.UNAVAILABLE),
    ],
)
def test_dts_dialog_norm_is_only_available_with_dts_or_imax_streams(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    audio_stream: str | None,
    expected_state: SwitchStates,
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.audio_stream = audio_stream
    isp.attributes.dts_dialog_norm = True

    update = sync_state(isp, monkeypatch, SwitchType.DTS_DIALOG_NORM)

    update.assert_called_once_with({SwitchAttr.STATE: expected_state})
