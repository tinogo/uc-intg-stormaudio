"""
Zone Module.

This module provides the commands for a single zone (e.g. Zone2 or a headphone zone)
of the StormAudio processor.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import logging
from collections.abc import Callable

from uc_intg_stormaudio.const import (
    MAX_TONE_CONTROL,
    MAX_VOLUME,
    MIN_TONE_CONTROL,
    MIN_VOLUME,
    StormAudioStates,
    StormAudioZoneCommands,
    ZoneSimpleCommands,
)
from uc_intg_stormaudio.device import StormAudioDevice
from uc_intg_stormaudio.device_attributes import LOUDNESS_MODES, ZoneAttributes

_LOG = logging.getLogger(__name__)


def _clamp_tone_control(value: int) -> int:
    return max(MIN_TONE_CONTROL, min(MAX_TONE_CONTROL, int(value)))


class StormAudioZone:
    """Commands and state of a zone of the StormAudio processor."""

    def __init__(self, device: StormAudioDevice, zone_id: int) -> None:
        """Initialize the zone."""
        self._device = device
        self.zone_id = zone_id

    @property
    def attributes(self) -> ZoneAttributes | None:
        """Return the current state of the zone, or None if the zone isn't known yet."""
        return self._device.device_attributes.zones.get(self.zone_id)

    @property
    def state(self) -> StormAudioStates:
        """Return the state of the processor the zone belongs to."""
        return self._device.state

    async def _send(self, command_format: str, *values: int) -> None:
        await self._device.custom_command(command_format.format(self.zone_id, *values))

    async def volume_x(self, volume: int) -> None:
        """Set the volume of the zone (on the absolute scale of the remotes)."""
        sanitized_volume = max(MIN_VOLUME, min(MAX_VOLUME, int(volume)))
        await self._send(
            StormAudioZoneCommands.VOLUME_X_FORMAT, sanitized_volume - MAX_VOLUME
        )

    async def volume_up(self) -> None:
        """Increase the volume of the zone by 1dB."""
        await self._send(StormAudioZoneCommands.VOLUME_UP_FORMAT)

    async def volume_down(self) -> None:
        """Decrease the volume of the zone by 1dB."""
        await self._send(StormAudioZoneCommands.VOLUME_DOWN_FORMAT)

    async def mute_on(self) -> None:
        """Mute the zone."""
        await self._send(StormAudioZoneCommands.MUTE_X_FORMAT, 1)

    async def mute_off(self) -> None:
        """Unmute the zone."""
        await self._send(StormAudioZoneCommands.MUTE_X_FORMAT, 0)

    async def mute_toggle(self) -> None:
        """Toggle the mute state of the zone."""
        await self._send(StormAudioZoneCommands.MUTE_TOGGLE_FORMAT)

    async def eq_on(self) -> None:
        """Enable the EQ of the zone."""
        await self._send(StormAudioZoneCommands.EQ_X_FORMAT, 1)

    async def eq_off(self) -> None:
        """Disable the EQ of the zone."""
        await self._send(StormAudioZoneCommands.EQ_X_FORMAT, 0)

    async def eq_toggle(self) -> None:
        """Toggle the EQ of the zone."""
        await self._send(StormAudioZoneCommands.EQ_TOGGLE_FORMAT)

    async def loudness_x(self, loudness_mode_id: int) -> None:
        """Set the loudness of the zone to the setting with the given ID."""
        if loudness_mode_id in LOUDNESS_MODES:
            await self._send(StormAudioZoneCommands.LOUDNESS_X_FORMAT, loudness_mode_id)

    async def bass_x(self, bass: int) -> None:
        """Set the bass of the zone to the given value in dB."""
        await self._send(
            StormAudioZoneCommands.BASS_X_FORMAT, _clamp_tone_control(bass)
        )

    async def bass_up(self) -> None:
        """Increase the bass of the zone by 1dB."""
        if attributes := self.attributes:
            await self.bass_x(attributes.bass + 1)

    async def bass_down(self) -> None:
        """Decrease the bass of the zone by 1dB."""
        if attributes := self.attributes:
            await self.bass_x(attributes.bass - 1)

    async def bass_reset(self) -> None:
        """Reset the bass of the zone."""
        await self.bass_x(0)

    async def treble_x(self, treble: int) -> None:
        """Set the treble of the zone to the given value in dB."""
        await self._send(
            StormAudioZoneCommands.TREBLE_X_FORMAT, _clamp_tone_control(treble)
        )

    async def treble_up(self) -> None:
        """Increase the treble of the zone by 1dB."""
        if attributes := self.attributes:
            await self.treble_x(attributes.treble + 1)

    async def treble_down(self) -> None:
        """Decrease the treble of the zone by 1dB."""
        if attributes := self.attributes:
            await self.treble_x(attributes.treble - 1)

    async def treble_reset(self) -> None:
        """Reset the treble of the zone."""
        await self.treble_x(0)

    async def zone2_source_on(self) -> None:
        """Play the Zone2 source instead of the main source in the zone."""
        await self._send(StormAudioZoneCommands.USE_ZONE2_X_FORMAT, 1)

    async def zone2_source_off(self) -> None:
        """Play the main source in the zone."""
        await self._send(StormAudioZoneCommands.USE_ZONE2_X_FORMAT, 0)

    async def zone2_source_toggle(self) -> None:
        """Toggle between the main source and the Zone2 source in the zone."""
        await self._send(StormAudioZoneCommands.USE_ZONE2_TOGGLE_FORMAT)

    async def profile_x(self, profile_name: str) -> None:
        """Activate the audio profile with the given name in the zone."""
        attributes = self.attributes
        profile_id = attributes.profiles.get(profile_name) if attributes else None

        if profile_id is None:
            _LOG.error("Unknown profile for zone %s: %s", self.zone_id, profile_name)
            return

        await self._send(StormAudioZoneCommands.PROFILE_X_FORMAT, profile_id)

    def simple_command_map(self) -> dict[str, Callable]:
        """Return a map of the zone's simple commands to their methods."""
        return {
            ZoneSimpleCommands.VOLUME_UP.value: self.volume_up,
            ZoneSimpleCommands.VOLUME_DOWN.value: self.volume_down,
            ZoneSimpleCommands.MUTE_ON.value: self.mute_on,
            ZoneSimpleCommands.MUTE_OFF.value: self.mute_off,
            ZoneSimpleCommands.MUTE_TOGGLE.value: self.mute_toggle,
            ZoneSimpleCommands.EQ_ON.value: self.eq_on,
            ZoneSimpleCommands.EQ_OFF.value: self.eq_off,
            ZoneSimpleCommands.EQ_TOGGLE.value: self.eq_toggle,
            ZoneSimpleCommands.LOUDNESS_OFF.value: lambda: self.loudness_x(0),
            ZoneSimpleCommands.LOUDNESS_LOW.value: lambda: self.loudness_x(1),
            ZoneSimpleCommands.LOUDNESS_MEDIUM.value: lambda: self.loudness_x(2),
            ZoneSimpleCommands.LOUDNESS_FULL.value: lambda: self.loudness_x(3),
            ZoneSimpleCommands.BASS_UP.value: self.bass_up,
            ZoneSimpleCommands.BASS_DOWN.value: self.bass_down,
            ZoneSimpleCommands.BASS_RESET.value: self.bass_reset,
            ZoneSimpleCommands.TREBLE_UP.value: self.treble_up,
            ZoneSimpleCommands.TREBLE_DOWN.value: self.treble_down,
            ZoneSimpleCommands.TREBLE_RESET.value: self.treble_reset,
            ZoneSimpleCommands.ZONE2_SOURCE_ON.value: self.zone2_source_on,
            ZoneSimpleCommands.ZONE2_SOURCE_OFF.value: self.zone2_source_off,
            ZoneSimpleCommands.ZONE2_SOURCE_TOGGLE.value: self.zone2_source_toggle,
        }
