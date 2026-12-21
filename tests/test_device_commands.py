"""Tests for sending commands to a StormAudio device and waiting for its response."""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any, cast
from unittest.mock import ANY, AsyncMock, MagicMock

import pytest

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates
from uc_intg_stormaudio.device import StormAudioDevice

type DeviceCommand = Callable[[StormAudioDevice], Coroutine[Any, Any, None]]

# Well below the command timeouts of the device (5 and 9 seconds).
FAST_RESPONSE_TIMEOUT = 1.0


POWER_COMMANDS = {"ssp.power.on": 2, "ssp.power.off": 0}
POWERED_ON = 2
POWERED_OFF = 0


def simulated_answer(command: str, proc_state: int) -> str:
    """Return the answer of a StormAudio device to the given command."""
    if command == "ssp.procstate":
        return f"ssp.procstate.[{proc_state}]"

    prefix, _, action = command.rpartition(".")
    if action in {"up", "down"} and prefix != "ssp.nav":
        return f"{prefix}.[1]"

    # Commands that set a value are answered with the new value.
    return command


class SimulatedConnection:
    """
    Stand-in for the device's TCP stream that records and answers each command.

    Without a delay, the answer is available before ``drain()`` returns.
    ``drain()`` yields to the event loop like a real stream does under
    back-pressure, which allows the read loop to process the answer before the
    caller continues.
    """

    def __init__(
        self, answer_delay: float | None = None, proc_state: int = POWERED_OFF
    ) -> None:
        self.reader = asyncio.StreamReader()
        self.sent_commands: list[str] = []
        self.answered = False
        self.proc_state = proc_state
        self._answer_delay = answer_delay

    def write(self, data: bytes) -> None:
        for command in data.decode().splitlines():
            self.sent_commands.append(command)
            if command in POWER_COMMANDS:
                self.proc_state = POWER_COMMANDS[command]
            elif command == "ssp.power.toggle":
                self.proc_state = (
                    POWERED_OFF if self.proc_state == POWERED_ON else POWERED_ON
                )
            answer = simulated_answer(command, self.proc_state)
            if self._answer_delay is None:
                self._answer(answer)
            else:
                asyncio.get_running_loop().call_later(
                    self._answer_delay, self._answer, answer
                )

    async def drain(self) -> None:
        await asyncio.sleep(0)

    def _answer(self, answer: str) -> None:
        self.answered = True
        self.reader.feed_data(f"{answer}\n".encode())


def run_command(
    isp: DeviceUnderTest,
    send_command: DeviceCommand,
    answer_delay: float | None = None,
    proc_state: int = POWERED_OFF,
) -> SimulatedConnection:
    async def scenario() -> SimulatedConnection:
        connection = SimulatedConnection(answer_delay, proc_state)
        writer = cast(asyncio.StreamWriter, connection)
        isp.device._connection = (connection.reader, writer)
        read_loop = asyncio.create_task(isp.device.maintain_connection())

        try:
            await asyncio.wait_for(
                send_command(isp.device), timeout=FAST_RESPONSE_TIMEOUT
            )
        finally:
            read_loop.cancel()

        return connection

    return isp.loop.run_until_complete(scenario())


@pytest.mark.parametrize(
    "send_command", [StormAudioDevice.mute_on, StormAudioDevice.power_on]
)
def test_command_returns_as_soon_as_the_device_answers(
    isp: DeviceUnderTest, send_command: DeviceCommand
) -> None:
    run_command(isp, send_command)


def call(method_name: str, *args: int | str) -> DeviceCommand:
    return lambda device: getattr(device, method_name)(*args)


TONE_CONTROLS = {
    "bass": "bass",
    "treble": "treble",
    "brightness": "brightness",
    "center_enhance": "c_en",
    "surround_enhance": "s_en",
    "lfe_enhance": "lfe_en",
}

VALUE_COMMAND_CASES = [
    ("volume_up", (), "ssp.vol.up"),
    ("volume_down", (), "ssp.vol.down"),
    ("volume_x", (45,), "ssp.vol.[-55.0]"),
    ("volume_x", (150,), "ssp.vol.[0.0]"),
    ("volume_x", (-5,), "ssp.vol.[-100.0]"),
] + [
    case
    for name, code in TONE_CONTROLS.items()
    for case in [
        (f"{name}_up", (), f"ssp.{code}.up"),
        (f"{name}_down", (), f"ssp.{code}.down"),
        (f"{name}_reset", (), f"ssp.{code}.[0]"),
        (f"{name}_x", (3,), f"ssp.{code}.[3]"),
        (f"{name}_x", (-10,), f"ssp.{code}.[-6]"),
        (f"{name}_x", (10,), f"ssp.{code}.[6]"),
    ]
]


@pytest.mark.parametrize(
    ("method_name", "args", "expected_command"),
    VALUE_COMMAND_CASES,
    ids=[f"{name}{list(args) or ''}" for name, args, _ in VALUE_COMMAND_CASES],
)
def test_value_command_is_sent_and_waits_for_the_new_value(
    isp: DeviceUnderTest, method_name: str, args: tuple[int, ...], expected_command: str
) -> None:
    connection = run_command(isp, call(method_name, *args), answer_delay=0.05)

    assert connection.sent_commands == [expected_command]
    assert connection.answered, "the command returned before the device answered"


ISP_SOURCES = {"Apple TV": 3}
ISP_PRESETS = {"Movie": 7}

WAITING_COMMAND_CASES = [
    ("power_on", (), ["ssp.power.on", "ssp.procstate"]),
    ("power_off", (), ["ssp.power.off", "ssp.procstate"]),
    ("mute_on", (), ["ssp.mute.on"]),
    ("mute_off", (), ["ssp.mute.off"]),
    ("select_source", ("Apple TV",), ["ssp.input.[3]"]),
    ("preset_x", ("Movie",), ["ssp.preset.[7]"]),
    ("cursor_up", (), ["ssp.nav.up"]),
    ("cursor_down", (), ["ssp.nav.down"]),
    ("cursor_left", (), ["ssp.nav.left"]),
    ("cursor_right", (), ["ssp.nav.right"]),
    ("cursor_enter", (), ["ssp.nav.ok"]),
    ("back", (), ["ssp.nav.back"]),
    ("loudness_off", (), ["ssp.loudness.[0]"]),
    ("loudness_low", (), ["ssp.loudness.[1]"]),
    ("loudness_medium", (), ["ssp.loudness.[2]"]),
    ("loudness_full", (), ["ssp.loudness.[3]"]),
    ("loudness_x", ("Medium",), ["ssp.loudness.[2]"]),
    ("dolby_mode_off", (), ["ssp.dolbymode.[0]"]),
    ("dolby_mode_movie", (), ["ssp.dolbymode.[1]"]),
    ("dolby_mode_music", (), ["ssp.dolbymode.[2]"]),
    ("dolby_mode_night", (), ["ssp.dolbymode.[3]"]),
    ("dolby_mode_x", ("Music",), ["ssp.dolbymode.[2]"]),
    ("dolby_center_spread_on", (), ["ssp.cspread.on"]),
    ("dolby_center_spread_off", (), ["ssp.cspread.off"]),
    ("dolby_virtualizer_on", (), ["ssp.dolbyvirtualizer.on"]),
    ("dolby_virtualizer_off", (), ["ssp.dolbyvirtualizer.off"]),
    ("dts_dialog_norm_on", (), ["ssp.dialognorm.on"]),
    ("dts_dialog_norm_off", (), ["ssp.dialognorm.off"]),
]


@pytest.mark.parametrize(
    ("method_name", "args", "expected_commands"),
    WAITING_COMMAND_CASES,
    ids=[f"{name}{list(args) or ''}" for name, args, _ in WAITING_COMMAND_CASES],
)
def test_command_is_sent_and_waits_for_the_answer(
    isp: DeviceUnderTest,
    method_name: str,
    args: tuple[str, ...],
    expected_commands: list[str],
) -> None:
    isp.attributes.sources = ISP_SOURCES
    isp.attributes.presets = ISP_PRESETS

    connection = run_command(isp, call(method_name, *args), answer_delay=0.05)

    assert connection.sent_commands == expected_commands
    assert connection.answered, "the command returned before the device answered"


@pytest.mark.parametrize(
    ("device_state", "proc_state", "expected_proc_state"),
    [
        (StormAudioStates.ON, POWERED_ON, POWERED_OFF),
        (StormAudioStates.OFF, POWERED_OFF, POWERED_ON),
        (StormAudioStates.UNKNOWN, POWERED_OFF, POWERED_ON),
    ],
)
def test_power_toggle_waits_for_the_opposite_power_state(
    isp: DeviceUnderTest,
    device_state: StormAudioStates,
    proc_state: int,
    expected_proc_state: int,
) -> None:
    isp.attributes.state = device_state

    connection = run_command(
        isp, StormAudioDevice.power_toggle, answer_delay=0.05, proc_state=proc_state
    )

    assert connection.sent_commands == ["ssp.power.toggle", "ssp.procstate"]
    assert connection.proc_state == expected_proc_state
    assert connection.answered, "the command returned before the device answered"


FIRE_AND_FORGET_CASES = [
    ("mute_toggle", (), "ssp.mute.toggle"),
    ("preset_next", (), "ssp.preset.next"),
    ("preset_prev", (), "ssp.preset.prev"),
    ("select_sound_mode", ("Auro-Matic",), "ssp.surroundmode.[4]"),
    ("storm_xt_on", (), "ssp.stormxt.on"),
    ("storm_xt_off", (), "ssp.stormxt.off"),
    ("storm_xt_toggle", (), "ssp.stormxt.toggle"),
    ("storm_xt_x", ("On",), "ssp.stormxt.on"),
    ("storm_xt_x", ("Off",), "ssp.stormxt.off"),
    ("imax_mode_x", ("Off",), "ssp.IMAXMode.off"),
    ("imax_mode_x", ("On",), "ssp.IMAXMode.on"),
    ("imax_mode_x", ("Auto",), "ssp.IMAXMode.auto"),
    ("auro_preset_small", (), "ssp.auropreset.[0]"),
    ("auro_preset_medium", (), "ssp.auropreset.[1]"),
    ("auro_preset_large", (), "ssp.auropreset.[2]"),
    ("auro_preset_speech", (), "ssp.auropreset.[3]"),
    ("auro_preset_x", ("Large",), "ssp.auropreset.[2]"),
    ("auro_strength_x", (0,), "ssp.aurostrength.[0]"),
    ("auro_strength_x", (15,), "ssp.aurostrength.[15]"),
    ("dolby_center_spread_toggle", (), "ssp.cspread.toggle"),
    ("dolby_virtualizer_toggle", (), "ssp.dolbyvirtualizer.toggle"),
    ("dts_dialog_norm_toggle", (), "ssp.dialognorm.toggle"),
    ("custom_command", ("ssp.input.list",), "ssp.input.list"),
]


@pytest.mark.parametrize(
    ("method_name", "args", "expected_command"),
    FIRE_AND_FORGET_CASES,
    ids=[f"{name}{list(args) or ''}" for name, args, _ in FIRE_AND_FORGET_CASES],
)
def test_command_is_sent(
    isp: DeviceUnderTest,
    method_name: str,
    args: tuple[int | str, ...],
    expected_command: str,
) -> None:
    connection = run_command(isp, call(method_name, *args))

    assert connection.sent_commands == [expected_command]


UNKNOWN_VALUE_CASES = [
    ("select_source", ("Unknown",)),
    ("preset_x", ("Unknown",)),
    ("select_sound_mode", ("Unknown",)),
    ("auro_preset_x", ("Unknown",)),
    ("loudness_x", ("Unknown",)),
    ("dolby_mode_x", ("Unknown",)),
    ("storm_xt_x", ("Unknown",)),
    ("imax_mode_x", ("Unknown",)),
    ("auro_strength_x", (-1,)),
    ("auro_strength_x", (16,)),
]


@pytest.mark.parametrize(
    ("method_name", "args"),
    UNKNOWN_VALUE_CASES,
    ids=[f"{name}{list(args)}" for name, args in UNKNOWN_VALUE_CASES],
)
def test_command_with_an_unknown_value_sends_nothing(
    isp: DeviceUnderTest, method_name: str, args: tuple[int | str, ...]
) -> None:
    isp.attributes.sources = ISP_SOURCES
    isp.attributes.presets = ISP_PRESETS

    connection = run_command(isp, call(method_name, *args))

    assert connection.sent_commands == []


@pytest.mark.parametrize(
    "send_command",
    [StormAudioDevice.mute_toggle, StormAudioDevice.mute_on],
    ids=["without waiting", "with waiting"],
)
def test_command_is_not_sent_without_a_connection(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    send_command: DeviceCommand,
) -> None:
    send_command_mock = AsyncMock()
    send_and_wait_mock = AsyncMock()
    monkeypatch.setattr(isp.device._client, "send_command", send_command_mock)
    monkeypatch.setattr(
        isp.device._client, "send_commands_and_wait", send_and_wait_mock
    )

    isp.loop.run_until_complete(send_command(isp.device))

    send_command_mock.assert_not_awaited()
    send_and_wait_mock.assert_not_awaited()


def test_close_connection_closes_the_open_connection(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    close = AsyncMock()
    monkeypatch.setattr(isp.device._client, "close", close)
    connection = (MagicMock(), MagicMock())
    isp.device._connection = connection

    isp.loop.run_until_complete(isp.device.close_connection())

    close.assert_awaited_once_with(connection)


def test_close_connection_ignores_a_connection_reset(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    close = AsyncMock(side_effect=ConnectionResetError)
    monkeypatch.setattr(isp.device._client, "close", close)
    isp.device._connection = (MagicMock(), MagicMock())

    isp.loop.run_until_complete(isp.device.close_connection())

    close.assert_awaited_once()


def test_close_connection_without_a_connection_does_nothing(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    close = AsyncMock()
    monkeypatch.setattr(isp.device._client, "close", close)

    isp.loop.run_until_complete(isp.device.close_connection())

    close.assert_not_awaited()


@pytest.mark.parametrize(
    ("send_command", "timeout", "prefix_match"),
    [
        (StormAudioDevice.power_on, 9, False),
        (StormAudioDevice.power_off, 9, False),
        (StormAudioDevice.power_toggle, 9, False),
        (StormAudioDevice.mute_on, 5.0, False),
        (StormAudioDevice.volume_up, 5.0, True),
    ],
    ids=["power_on", "power_off", "power_toggle", "mute_on", "volume_up"],
)
def test_command_waits_with_its_timeout_and_response_matching(
    isp: DeviceUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    send_command: DeviceCommand,
    timeout: float,
    prefix_match: bool,
) -> None:
    send_and_wait = AsyncMock()
    monkeypatch.setattr(isp.device._client, "send_commands_and_wait", send_and_wait)
    connection = (MagicMock(), MagicMock())
    isp.device._connection = connection

    isp.loop.run_until_complete(send_command(isp.device))

    send_and_wait.assert_awaited_once_with(connection, ANY, ANY, timeout, prefix_match)


def test_connection_is_established_to_the_configured_address(
    isp: DeviceUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    connection = (MagicMock(), MagicMock())
    open_connection = AsyncMock(return_value=connection)
    monkeypatch.setattr(asyncio, "open_connection", open_connection)

    result = isp.loop.run_until_complete(isp.device.establish_connection())

    assert result == connection
    open_connection.assert_awaited_once_with("127.0.0.1", 23)


def test_received_messages_update_the_device(isp: DeviceUnderTest) -> None:
    async def receive() -> None:
        reader = asyncio.StreamReader()
        reader.feed_data(b"ssp.mute.on\n")
        reader.feed_eof()
        isp.device._connection = (reader, cast(asyncio.StreamWriter, MagicMock()))
        await isp.device.maintain_connection()

    isp.loop.run_until_complete(receive())

    assert isp.attributes.muted is True
    isp.push_update.assert_called_once()
