"""Tests for the remote entity."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from ucapi import StatusCodes
from ucapi.remote import Attributes as RemoteAttr
from ucapi.remote import Commands, Features
from ucapi.remote import States as RemoteStates

from tests.helpers import SIMPLE_COMMAND_METHODS, DeviceUnderTest
from uc_intg_stormaudio.const import SimpleCommands, StormAudioStates
from uc_intg_stormaudio.entities.remote import StormAudioRemote


@pytest.fixture
def sleep(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Replace the delay between repeated commands."""
    mock = AsyncMock()
    monkeypatch.setattr("uc_intg_stormaudio.entities.remote.asyncio.sleep", mock)
    return mock


def create_remote(isp: DeviceUnderTest) -> StormAudioRemote:
    return StormAudioRemote(isp.device.device_config, isp.device)


def test_remote_is_set_up_from_the_config(isp: DeviceUnderTest) -> None:
    remote = create_remote(isp)

    assert remote.id == "remote.isp"
    assert remote.name == {"en": "ISP Remote"}
    assert remote.features == [Features.ON_OFF, Features.SEND_CMD, Features.TOGGLE]
    assert remote.options == {
        "simple_commands": [member.value for member in SimpleCommands]
    }
    assert remote.attributes == {}


def send_command(
    isp: DeviceUnderTest, cmd_id: str, params: dict[str, Any] | None = None
) -> StatusCodes:
    remote = create_remote(isp)
    return isp.loop.run_until_complete(remote.command(cmd_id, params, websocket=None))


@pytest.mark.parametrize(
    ("cmd_id", "method_name"),
    [
        (Commands.ON, "power_on"),
        (Commands.OFF, "power_off"),
        (Commands.TOGGLE, "power_toggle"),
        *SIMPLE_COMMAND_METHODS.items(),
    ],
)
def test_command_calls_the_device(
    isp: DeviceUnderTest, device_calls: MagicMock, cmd_id: str, method_name: str
) -> None:
    assert send_command(isp, cmd_id) == StatusCodes.OK
    assert device_calls.mock_calls == [getattr(call, method_name)()]


@pytest.mark.parametrize(
    ("command", "expected_call"),
    [
        ("MUTE_ON", call.mute_on()),
        ("PRESET_Movie", call.preset_x("Movie")),
        ("SOURCE_Apple TV", call.select_source("Apple TV")),
        ("VOLUME_45", call.volume_x(45)),
        ("ssp.mute.on", call.custom_command("ssp.mute.on")),
    ],
)
def test_send_command_calls_the_device(
    isp: DeviceUnderTest,
    device_calls: MagicMock,
    sleep: AsyncMock,
    command: str,
    expected_call: Any,
) -> None:
    status = send_command(isp, Commands.SEND_CMD, {"command": command})

    assert status == StatusCodes.OK
    assert device_calls.mock_calls == [expected_call]
    sleep.assert_awaited_once_with(0.1)


def test_send_command_is_repeated_with_the_delay(
    isp: DeviceUnderTest, device_calls: MagicMock, sleep: AsyncMock
) -> None:
    params = {"command": "MUTE_TOGGLE", "repeat": 3, "delay": 250}

    assert send_command(isp, Commands.SEND_CMD, params) == StatusCodes.OK
    assert device_calls.mock_calls == [call.mute_toggle()] * 3
    assert sleep.await_args_list == [call(0.25)] * 3


def test_send_command_without_delay_does_not_wait(
    isp: DeviceUnderTest, device_calls: MagicMock, sleep: AsyncMock
) -> None:
    params = {"command": "MUTE_TOGGLE", "repeat": 2, "delay": 0}

    assert send_command(isp, Commands.SEND_CMD, params) == StatusCodes.OK
    assert device_calls.mock_calls == [call.mute_toggle()] * 2
    sleep.assert_not_awaited()


def test_send_command_sequence_calls_the_device_in_order(
    isp: DeviceUnderTest, device_calls: MagicMock, sleep: AsyncMock
) -> None:
    params = {"sequence": ["MUTE_ON", "VOLUME_40"], "repeat": 2, "delay": 50}

    assert send_command(isp, Commands.SEND_CMD_SEQUENCE, params) == StatusCodes.OK
    assert device_calls.mock_calls == [
        call.mute_on(),
        call.mute_on(),
        call.volume_x(40),
        call.volume_x(40),
    ]
    assert sleep.await_args_list == [call(0.05)] * 4


def test_send_command_sequence_uses_the_default_repeat_and_delay(
    isp: DeviceUnderTest, device_calls: MagicMock, sleep: AsyncMock
) -> None:
    params = {"sequence": ["MUTE_ON", "VOLUME_40"]}

    assert send_command(isp, Commands.SEND_CMD_SEQUENCE, params) == StatusCodes.OK
    assert device_calls.mock_calls == [call.mute_on(), call.volume_x(40)]
    assert sleep.await_args_list == [call(0.1)] * 2


def test_send_command_with_the_shortest_delay_waits(
    isp: DeviceUnderTest, device_calls: MagicMock, sleep: AsyncMock
) -> None:
    params = {"command": "MUTE_TOGGLE", "delay": 1}

    assert send_command(isp, Commands.SEND_CMD, params) == StatusCodes.OK
    assert device_calls.mock_calls == [call.mute_toggle()]
    sleep.assert_awaited_once_with(0.001)


@pytest.mark.parametrize(
    ("cmd_id", "params"),
    [
        (Commands.SEND_CMD, None),
        (Commands.SEND_CMD, {"command": ""}),
        (Commands.SEND_CMD_SEQUENCE, None),
        (Commands.SEND_CMD_SEQUENCE, {"sequence": []}),
        (Commands.SEND_CMD, {"command": "VOLUME_loud"}),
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


def test_device_error_is_a_server_error(
    isp: DeviceUnderTest, device_calls: MagicMock
) -> None:
    device_calls.power_on.side_effect = RuntimeError("connection lost")

    assert send_command(isp, Commands.ON) == StatusCodes.SERVER_ERROR


@pytest.mark.parametrize(
    ("device_state", "expected_state"),
    [
        (StormAudioStates.ON, RemoteStates.ON),
        (StormAudioStates.OFF, RemoteStates.OFF),
        (StormAudioStates.UNAVAILABLE, RemoteStates.UNAVAILABLE),
        (StormAudioStates.UNKNOWN, RemoteStates.UNKNOWN),
    ],
)
def test_sync_state_updates_the_state(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    device_state: StormAudioStates,
    expected_state: RemoteStates,
) -> None:
    remote = create_remote(isp)
    update = MagicMock()
    monkeypatch.setattr(remote, "update", update)
    isp.attributes.state = device_state

    isp.loop.run_until_complete(remote.sync_state())

    assert remote.map_entity_states(device_state) == expected_state
    update.assert_called_once_with({RemoteAttr.STATE: expected_state})
