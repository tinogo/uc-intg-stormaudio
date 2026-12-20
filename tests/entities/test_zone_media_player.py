"""Tests for the zone media player entity."""

from typing import Any
from unittest.mock import MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.media_player import Attributes as MediaAttr
from ucapi.media_player import Commands, DeviceClasses, Features, Options
from ucapi.media_player import States as MediaPlayerStates

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates, ZoneSimpleCommands
from uc_intg_stormaudio.device_attributes import ZoneAttributes
from uc_intg_stormaudio.entities.zone_media_player import StormAudioZoneMediaPlayer


def create_media_player(isp: DeviceUnderTest) -> StormAudioZoneMediaPlayer:
    return StormAudioZoneMediaPlayer(isp.device.device_config, isp.device, "Zone2", 2)


def send_command(
    isp: DeviceUnderTest, cmd_id: str, params: dict[str, Any] | None = None
) -> StatusCodes:
    media_player = create_media_player(isp)
    return isp.loop.run_until_complete(
        media_player.command(cmd_id, params, websocket=None)
    )


def test_zone_media_player_is_set_up_from_the_zone(isp: DeviceUnderTest) -> None:
    media_player = create_media_player(isp)

    assert media_player.id == "media_player.isp.zone_2"
    assert media_player.name == {"en": "ISP Zone2"}
    assert media_player.device_class == DeviceClasses.RECEIVER
    assert media_player.features == [
        Features.VOLUME,
        Features.VOLUME_UP_DOWN,
        Features.MUTE,
        Features.UNMUTE,
        Features.MUTE_TOGGLE,
        Features.SELECT_SOUND_MODE,
    ]
    assert media_player.options == {
        Options.SIMPLE_COMMANDS: [member.value for member in ZoneSimpleCommands]
    }
    assert media_player.attributes == {}


@pytest.mark.parametrize(
    ("cmd_id", "params", "expected_command"),
    [
        (Commands.VOLUME_UP, None, "ssp.zones.volume.up.[2]"),
        (Commands.VOLUME_DOWN, None, "ssp.zones.volume.down.[2]"),
        (Commands.MUTE, None, "ssp.zones.mute.[2, 1]"),
        (Commands.UNMUTE, None, "ssp.zones.mute.[2, 0]"),
        (Commands.MUTE_TOGGLE, None, "ssp.zones.mute.toggle.[2]"),
        (ZoneSimpleCommands.EQ_TOGGLE, None, "ssp.zones.eq.toggle.[2]"),
        (Commands.VOLUME, {"volume": 45}, "ssp.zones.volume.[2, -55]"),
        (Commands.VOLUME, {"volume": 0}, "ssp.zones.volume.[2, -100]"),
        (Commands.SELECT_SOUND_MODE, {"mode": "Downmix"}, "ssp.zones.profiles.[2, 11]"),
    ],
)
def test_command_is_sent_to_the_zone(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    cmd_id: str,
    params: dict[str, Any] | None,
    expected_command: str,
) -> None:
    isp.attributes.zones[2] = ZoneAttributes(profiles={"Downmix": 11})

    assert send_command(isp, cmd_id, params) == StatusCodes.OK
    assert device_calls.mock_calls == [call.custom_command(expected_command)]


@pytest.mark.parametrize(
    ("cmd_id", "params"),
    [
        (Commands.VOLUME, None),
        (Commands.VOLUME, {}),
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


@pytest.mark.parametrize("cmd_id", [Commands.ON, Commands.SELECT_SOURCE])
def test_unsupported_command_is_not_implemented(
    isp: DeviceUnderTest, device_calls: MagicMock, cmd_id: str
) -> None:
    assert send_command(isp, cmd_id) == StatusCodes.NOT_IMPLEMENTED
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
    device_calls.custom_command.side_effect = error

    assert send_command(isp, Commands.MUTE) == expected_status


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


def test_sync_state_updates_the_zone_attributes(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.zones[2] = ZoneAttributes(
        volume=25, muted=True, profiles={"Downmix": 11, "Night": 12}, profile_id=12
    )

    sync_state(isp, monkeypatch).assert_called_once_with(
        {
            MediaAttr.STATE: MediaPlayerStates.ON,
            MediaAttr.VOLUME: 25,
            MediaAttr.MUTED: True,
            MediaAttr.SOUND_MODE: "Night",
            MediaAttr.SOUND_MODE_LIST: ["Downmix", "Night"],
        }
    )


def test_sync_state_of_an_unknown_zone_only_updates_the_state(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    isp.attributes.state = StormAudioStates.OFF

    sync_state(isp, monkeypatch).assert_called_once_with(
        {MediaAttr.STATE: MediaPlayerStates.OFF}
    )
