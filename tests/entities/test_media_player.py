"""Tests for the media player entity."""

from typing import Any
from unittest.mock import MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.media_player import Attributes as MediaAttr
from ucapi.media_player import Commands, DeviceClasses, Features, Options
from ucapi.media_player import States as MediaPlayerStates

from tests.helpers import SIMPLE_COMMAND_METHODS, DeviceUnderTest
from uc_intg_stormaudio.const import SimpleCommands, StormAudioStates
from uc_intg_stormaudio.entities.media_player import StormAudioMediaPlayer

COMMAND_METHODS = {
    Commands.ON: "power_on",
    Commands.OFF: "power_off",
    Commands.TOGGLE: "power_toggle",
    Commands.VOLUME_UP: "volume_up",
    Commands.VOLUME_DOWN: "volume_down",
    Commands.MUTE: "mute_on",
    Commands.UNMUTE: "mute_off",
    Commands.MUTE_TOGGLE: "mute_toggle",
    Commands.CURSOR_UP: "cursor_up",
    Commands.CURSOR_DOWN: "cursor_down",
    Commands.CURSOR_LEFT: "cursor_left",
    Commands.CURSOR_RIGHT: "cursor_right",
    Commands.CURSOR_ENTER: "cursor_enter",
    Commands.BACK: "back",
    Commands.HOME: "back",
}


def create_media_player(isp: DeviceUnderTest) -> StormAudioMediaPlayer:
    return StormAudioMediaPlayer(isp.device.device_config, isp.device)


def send_command(
    isp: DeviceUnderTest, cmd_id: str, params: dict[str, Any] | None = None
) -> StatusCodes:
    media_player = create_media_player(isp)
    return isp.loop.run_until_complete(
        media_player.command(cmd_id, params, websocket=None)
    )


def test_media_player_is_set_up_from_the_config(isp: DeviceUnderTest) -> None:
    media_player = create_media_player(isp)

    assert media_player.id == "media_player.isp"
    assert media_player.name == {"en": "ISP Media Player"}
    assert media_player.device_class == DeviceClasses.RECEIVER
    assert media_player.features == [
        Features.ON_OFF,
        Features.DPAD,
        Features.TOGGLE,
        Features.VOLUME,
        Features.VOLUME_UP_DOWN,
        Features.HOME,
        Features.MUTE,
        Features.UNMUTE,
        Features.MUTE_TOGGLE,
        Features.SELECT_SOUND_MODE,
        Features.SELECT_SOURCE,
    ]
    assert media_player.options == {
        Options.SIMPLE_COMMANDS: [member.value for member in SimpleCommands]
    }
    assert media_player.attributes == {}


def test_every_simple_command_has_an_expected_method() -> None:
    assert set(SIMPLE_COMMAND_METHODS) == set(SimpleCommands)


@pytest.mark.parametrize(
    ("cmd_id", "method_name"),
    [*COMMAND_METHODS.items(), *SIMPLE_COMMAND_METHODS.items()],
)
def test_command_calls_the_device(
    isp: DeviceUnderTest, device_calls: MagicMock, cmd_id: str, method_name: str
) -> None:
    assert send_command(isp, cmd_id) == StatusCodes.OK
    assert device_calls.mock_calls == [getattr(call, method_name)()]


@pytest.mark.parametrize(
    ("cmd_id", "params", "expected_call"),
    [
        (Commands.VOLUME, {"volume": 45}, call.volume_x(45)),
        (Commands.VOLUME, {"volume": 0}, call.volume_x(0)),
        (
            Commands.SELECT_SOURCE,
            {"source": "Apple TV"},
            call.select_source("Apple TV"),
        ),
        (
            Commands.SELECT_SOUND_MODE,
            {"mode": "Native"},
            call.select_sound_mode("Native"),
        ),
    ],
)
def test_command_with_parameter_calls_the_device(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    cmd_id: str,
    params: dict[str, Any],
    expected_call: Any,
) -> None:
    assert send_command(isp, cmd_id, params) == StatusCodes.OK
    assert device_calls.mock_calls == [expected_call]


@pytest.mark.parametrize(
    ("cmd_id", "params"),
    [
        (Commands.VOLUME, None),
        (Commands.VOLUME, {}),
        (Commands.SELECT_SOURCE, None),
        (Commands.SELECT_SOURCE, {"source": ""}),
        (Commands.SELECT_SOUND_MODE, None),
        (Commands.SELECT_SOUND_MODE, {"mode": ""}),
    ],
)
def test_command_without_its_parameter_is_a_bad_request(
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
    assert send_command(isp, Commands.PLAY_PAUSE) == StatusCodes.NOT_IMPLEMENTED
    assert device_calls.mock_calls == []


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (ValueError("invalid volume"), StatusCodes.BAD_REQUEST),
        (RuntimeError("connection lost"), StatusCodes.SERVER_ERROR),
    ],
)
def test_device_error_is_reported(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    error: Exception,
    expected_status: StatusCodes,
) -> None:
    device_calls.volume_x.side_effect = error

    assert send_command(isp, Commands.VOLUME, {"volume": 45}) == expected_status


@pytest.mark.parametrize(
    ("device_state", "expected_state"),
    [
        (StormAudioStates.ON, MediaPlayerStates.ON),
        (StormAudioStates.OFF, MediaPlayerStates.OFF),
        (StormAudioStates.UNAVAILABLE, MediaPlayerStates.UNAVAILABLE),
        (StormAudioStates.UNKNOWN, MediaPlayerStates.UNKNOWN),
    ],
)
def test_device_state_is_mapped(
    isp: DeviceUnderTest,
    device_state: StormAudioStates,
    expected_state: MediaPlayerStates,
) -> None:
    assert create_media_player(isp).map_entity_states(device_state) == expected_state


def sync_state(isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    media_player = create_media_player(isp)
    update = MagicMock()
    monkeypatch.setattr(media_player, "update", update)
    isp.loop.run_until_complete(media_player.sync_state())
    return update


def test_sync_state_updates_the_attributes(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    attributes = isp.attributes
    attributes.state = StormAudioStates.ON
    attributes.audio_stream = "Dolby Atmos"
    attributes.audio_format = "7.1.4"
    attributes.audio_sample_rate = "48 kHz"
    attributes.sources = {"Apple TV": 3, "Blu-ray": 4}
    attributes.source_id = 4
    attributes.upmixer_mode_id = 4
    attributes.actual_upmixer_mode_id = 0
    attributes.volume = 45
    attributes.muted = True

    update = sync_state(isp, monkeypatch)

    update.assert_called_once_with(
        {
            MediaAttr.STATE: MediaPlayerStates.ON,
            MediaAttr.MEDIA_TITLE: "Audio: Dolby Atmos, 7.1.4, 48 kHz",
            MediaAttr.SOURCE: "Blu-ray",
            MediaAttr.SOURCE_LIST: ["Apple TV", "Blu-ray"],
            MediaAttr.SOUND_MODE: "Auro-Matic",
            MediaAttr.SOUND_MODE_LIST: [
                "Native",
                "Stereo Downmix",
                "Dolby Surround",
                "DTS Neural:X",
                "Auro-Matic",
            ],
            MediaAttr.VOLUME: 45,
            MediaAttr.MUTED: True,
        }
    )


def test_sync_state_without_an_audio_stream_has_no_media_title(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    isp.attributes.audio_stream = "None"

    update = sync_state(isp, monkeypatch)

    (attributes,), _ = update.call_args
    assert attributes[MediaAttr.MEDIA_TITLE] is None
