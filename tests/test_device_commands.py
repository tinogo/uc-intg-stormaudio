"""Tests for sending commands to a StormAudio device and waiting for its response."""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any, cast

import pytest

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.device import StormAudioDevice

type DeviceCommand = Callable[[StormAudioDevice], Coroutine[Any, Any, None]]

# Well below the command timeouts of the device (5 and 9 seconds).
FAST_RESPONSE_TIMEOUT = 1.0


def simulated_answer(command: str) -> str:
    """Return the answer of a StormAudio device to the given command."""
    if command == "ssp.procstate":
        return "ssp.procstate.[2]"

    prefix, _, action = command.rpartition(".")
    if action in {"up", "down"}:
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

    def __init__(self, answer_delay: float | None = None) -> None:
        self.reader = asyncio.StreamReader()
        self.sent_commands: list[str] = []
        self.answered = False
        self._answer_delay = answer_delay

    def write(self, data: bytes) -> None:
        for command in data.decode().splitlines():
            self.sent_commands.append(command)
            answer = simulated_answer(command)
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
    isp: DeviceUnderTest, send_command: DeviceCommand, answer_delay: float | None = None
) -> SimulatedConnection:
    async def scenario() -> SimulatedConnection:
        connection = SimulatedConnection(answer_delay)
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


def call(method_name: str, *args: int) -> DeviceCommand:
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
