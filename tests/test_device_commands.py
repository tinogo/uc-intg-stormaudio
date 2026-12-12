"""Tests for sending commands to a StormAudio device and waiting for its response."""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any, cast

import pytest

from tests.conftest import DeviceUnderTest
from uc_intg_stormaudio.device import StormAudioDevice

# Well below the command timeouts of the device (5 and 9 seconds).
FAST_RESPONSE_TIMEOUT = 1.0


class InstantlyAnsweringWriter:
    """
    Stand-in for the device's TCP stream that answers each command instantly.

    The answer is available before ``drain()`` returns. ``drain()`` yields to the
    event loop like a real stream does under back-pressure, which allows the read
    loop to process the answer before the caller continues.
    """

    def __init__(self, reader: asyncio.StreamReader, answers: dict[str, str]) -> None:
        self._reader = reader
        self._answers = answers

    def write(self, data: bytes) -> None:
        for command in data.decode().splitlines():
            if answer := self._answers.get(command):
                self._reader.feed_data(f"{answer}\n".encode())

    async def drain(self) -> None:
        await asyncio.sleep(0)


@pytest.mark.parametrize(
    ("send_command", "answers"),
    [
        (StormAudioDevice.mute_on, {"ssp.mute.on": "ssp.mute.on"}),
        (StormAudioDevice.power_on, {"ssp.procstate": "ssp.procstate.[2]"}),
    ],
)
def test_command_returns_as_soon_as_the_device_answers(
    isp: DeviceUnderTest,
    send_command: Callable[[StormAudioDevice], Coroutine[Any, Any, None]],
    answers: dict[str, str],
) -> None:
    async def scenario() -> None:
        reader = asyncio.StreamReader()
        writer = cast(asyncio.StreamWriter, InstantlyAnsweringWriter(reader, answers))
        isp.device._connection = (reader, writer)
        read_loop = asyncio.create_task(isp.device.maintain_connection())

        try:
            await asyncio.wait_for(
                send_command(isp.device), timeout=FAST_RESPONSE_TIMEOUT
            )
        finally:
            read_loop.cancel()

    isp.loop.run_until_complete(scenario())
