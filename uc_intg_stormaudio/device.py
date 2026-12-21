"""
Device Communication Module.

This module handles all communication with your device. It manages connections,
sends commands, and tracks the device state.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import json
import logging
from collections.abc import Callable
from typing import Any

from ucapi_framework import PersistentConnectionDevice

from uc_intg_stormaudio.const import (
    MAX_TONE_CONTROL,
    MAX_VOLUME,
    MIN_TONE_CONTROL,
    MIN_VOLUME,
    StormAudioCommands,
    StormAudioResponses,
    StormAudioStates,
)
from uc_intg_stormaudio.device_attributes import (
    StormAudioDeviceAttributes,
    ZoneAttributes,
)
from uc_intg_stormaudio.helpers import fix_json
from uc_intg_stormaudio.stormaudio import StormAudioClient

_LOG = logging.getLogger(__name__)

MAX_TIME_OUT = 9  # the current command timeout is 10 seconds. Therefore, we need to be below that threshold.


def _parse_values(payload: str) -> list[Any]:
    """Parse the JSON list payload of a response message."""
    return json.loads(payload)


def _first_value(payload: str) -> Any:
    """Return the first value of the JSON list payload of a response message."""
    value, *_tail = _parse_values(payload)
    return value


def _zone_volume(value: float) -> int:
    """Convert the relative volume of a zone to the absolute scale of the remotes."""
    return int(value) + MAX_VOLUME


# The zone attribute and value conversion of each "ssp.zones.<name>.[zone, value]" response.
_ZONE_VALUE_RESPONSES: dict[str, tuple[str, Callable[[Any], Any]]] = {
    StormAudioResponses.ZONES_VOLUME_X: ("volume", _zone_volume),
    StormAudioResponses.ZONES_MUTE_X: ("muted", bool),
    StormAudioResponses.ZONES_EQ_X: ("eq", bool),
    StormAudioResponses.ZONES_LOUDNESS_X: ("loudness_mode_id", int),
    StormAudioResponses.ZONES_BASS_X: ("bass", int),
    StormAudioResponses.ZONES_TREBLE_X: ("treble", int),
    StormAudioResponses.ZONES_USE_ZONE2_X: ("use_zone2_source", bool),
    StormAudioResponses.ZONES_PROFILE_X: ("profile_id", int),
}


def _id_for_name[K](modes: dict[K, str], name: str) -> K | None:
    """Return the id of the mode with the given name, or None if not found."""
    return next((mode_id for mode_id, mode in modes.items() if mode == name), None)


class StormAudioDevice(PersistentConnectionDevice):
    """StormAudio Device."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the device."""
        super().__init__(*args, **kwargs)

        self.device_attributes: StormAudioDeviceAttributes = (
            StormAudioDeviceAttributes()
        )

        self._client = StormAudioClient(self.address, self.device_config.port)
        self._listed_zones: dict[str, int] = {}

    @property
    def address(self) -> str:
        """Return the device address."""
        return self._device_config.address

    @property
    def identifier(self) -> str:
        """Return the device identifier."""
        return self._device_config.identifier

    @property
    def log_id(self) -> str:
        """Return a log identifier for debugging."""
        return self.name if self.name else self.identifier

    @property
    def name(self) -> str:
        """Return the device name."""
        return self._device_config.name

    @property
    def state(self) -> StormAudioStates:
        """Return the current device state."""
        return self.device_attributes.state

    async def establish_connection(self) -> Any:
        """Establish connection to the device."""
        return await self._client.connect()

    async def close_connection(self) -> None:
        """Close the connection."""
        if self._connection:
            try:
                await self._client.close(self._connection)
            except ConnectionResetError as error:
                _LOG.warning(
                    "[%s] Received: %s. Ignoring, as connection cleanup is handled by UCAPI-Framework",
                    self.log_id,
                    error,
                )

    async def maintain_connection(self) -> None:
        """Maintain the connection."""
        await self._client.parse_response_messages(
            self._connection, self._handle_message
        )

    def _handle_message(self, message: str) -> None:
        """Apply a response message to the device attributes and notify entities."""
        if self._apply_message(message):
            self._update_attributes()

    def _apply_message(self, message: str) -> bool:
        """
        Apply a response message to the device attributes.

        :return: True if the entities need to be updated.
        """
        attributes = self.device_attributes

        # Responses without a value payload
        match message:
            case StormAudioResponses.MUTE_ON | StormAudioResponses.MUTE_OFF:
                attributes.muted = message == StormAudioResponses.MUTE_ON
                return True
            case StormAudioResponses.STORM_XT_ON | StormAudioResponses.STORM_XT_OFF:
                attributes.storm_xt_active = message == StormAudioResponses.STORM_XT_ON
                return True
            case (
                StormAudioResponses.IMAX_MODE_ON
                | StormAudioResponses.IMAX_MODE_OFF
                | StormAudioResponses.IMAX_MODE_AUTO
            ):
                attributes.imax_mode_id = message.removeprefix(
                    StormAudioResponses.IMAX_MODE_X
                )
                return True
            case (
                StormAudioResponses.DOLBY_CENTER_SPREAD_ON
                | StormAudioResponses.DOLBY_CENTER_SPREAD_OFF
            ):
                attributes.dolby_center_spread = (
                    message == StormAudioResponses.DOLBY_CENTER_SPREAD_ON
                )
                return True
            case (
                StormAudioResponses.DOLBY_VIRTUALIZER_ON
                | StormAudioResponses.DOLBY_VIRTUALIZER_OFF
            ):
                attributes.dolby_virtualizer = (
                    message == StormAudioResponses.DOLBY_VIRTUALIZER_ON
                )
                return True
            case (
                StormAudioResponses.DTS_DIALOG_NORM_ON
                | StormAudioResponses.DTS_DIALOG_NORM_OFF
            ):
                attributes.dts_dialog_norm = (
                    message == StormAudioResponses.DTS_DIALOG_NORM_ON
                )
                return True
            case (
                StormAudioResponses.PROC_STATE_OFF
                | StormAudioResponses.PROC_STATE_INDETERMINATE
            ):
                # Maps both the initialization and the process of shutting down to OFF
                # as they are not "fully booted"
                attributes.state = StormAudioStates.OFF
                return True
            case StormAudioResponses.PROC_STATE_ON:
                attributes.state = StormAudioStates.ON
                return True
            case StormAudioResponses.INPUT_LIST_START:
                attributes.sources = {}
                return False
            case StormAudioResponses.INPUT_LIST_END:
                self.update_config(sources=attributes.sources)
                return True
            case StormAudioResponses.PRESET_LIST_START:
                attributes.presets = {}
                return False
            case StormAudioResponses.PRESET_LIST_END:
                self.update_config(presets=attributes.presets)
                return True
            case StormAudioResponses.ZONES_LIST_START:
                self._listed_zones = {}
                return False
            case StormAudioResponses.ZONES_LIST_END:
                self._finish_zone_list()
                return True
            case StormAudioResponses.ZONES_PROFILES_START:
                for zone in attributes.zones.values():
                    zone.profiles = {}
                return False
            case StormAudioResponses.ZONES_PROFILES_END:
                return True

        # Responses with a value payload, e.g. "ssp.vol.[-55.0]"
        prefix, bracket, rest = message.partition("[")
        if not bracket:
            return False
        payload = bracket + rest

        match prefix:
            case StormAudioResponses.AUDIO_FORMAT_X:
                attributes.audio_format = payload[1:-1]
            case StormAudioResponses.AUDIO_SAMPLE_RATE_X:
                attributes.audio_sample_rate = payload[1:-1]
            case StormAudioResponses.AUDIO_STREAM_X:
                attributes.audio_stream = payload[1:-1]
            case StormAudioResponses.DOLBY_MODE_X:
                attributes.dolby_mode_id = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_INPUT_X:
                attributes.hdmi_1.input_name = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_TIMING_X:
                attributes.hdmi_1.timing = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_COPY_PROTECTION_X:
                attributes.hdmi_1.copy_protection = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_COLOR_SPACE_X:
                attributes.hdmi_1.color_space = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_COLOR_DEPTH_X:
                attributes.hdmi_1.color_depth = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_MODE_X:
                attributes.hdmi_1.mode = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_1_HDR_X:
                attributes.hdmi_1.hdr = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_INPUT_X:
                attributes.hdmi_2.input_name = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_TIMING_X:
                attributes.hdmi_2.timing = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_COPY_PROTECTION_X:
                attributes.hdmi_2.copy_protection = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_COLOR_SPACE_X:
                attributes.hdmi_2.color_space = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_COLOR_DEPTH_X:
                attributes.hdmi_2.color_depth = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_MODE_X:
                attributes.hdmi_2.mode = _first_value(payload)
            case StormAudioResponses.VIDEO_HDMI_2_HDR_X:
                attributes.hdmi_2.hdr = _first_value(payload)
            case StormAudioResponses.INPUT_LIST_X:
                input_name, input_id, *_tail = _parse_values(fix_json(payload))
                attributes.sources[input_name] = input_id
                return False
            case StormAudioResponses.INPUT_X:
                attributes.source_id = _first_value(payload)
            case StormAudioResponses.PRESET_LIST_X:
                preset_name, preset_id, *_tail = _parse_values(fix_json(payload))
                attributes.presets[preset_name] = preset_id
                return False
            case StormAudioResponses.PRESET_X:
                attributes.preset_id = _first_value(payload)
            case StormAudioResponses.LOUDNESS_X:
                attributes.loudness_mode_id = _first_value(payload)
            case StormAudioResponses.SURROUND_MODE_X:
                attributes.upmixer_mode_id = _first_value(payload)
            case StormAudioResponses.ALLOWED_MODE_X:
                attributes.actual_upmixer_mode_id = _first_value(payload)
            case StormAudioResponses.VOLUME_X:
                # The UC remotes currently only support absolute volume scales.
                # That's why we need to convert the relative values from the ISPs.
                attributes.volume = int(_first_value(payload)) + MAX_VOLUME
            case StormAudioResponses.BASS_X:
                attributes.bass = _first_value(payload)
            case StormAudioResponses.TREBLE_X:
                attributes.treble = _first_value(payload)
            case StormAudioResponses.BRIGHTNESS_X:
                attributes.brightness = _first_value(payload)
            case StormAudioResponses.CENTER_ENHANCE_X:
                attributes.center_enhance = _first_value(payload)
            case StormAudioResponses.SURROUND_ENHANCE_X:
                attributes.surround_enhance = _first_value(payload)
            case StormAudioResponses.LFE_ENHANCE_X:
                attributes.lfe_enhance = _first_value(payload)
            case StormAudioResponses.AURO_PRESET_X:
                attributes.auro_preset_id = _first_value(payload)
            case StormAudioResponses.AURO_STRENGTH_X:
                attributes.auro_strength = _first_value(payload)
            case StormAudioResponses.ZONES_LIST_X:
                self._apply_zone_list_entry(payload)
                return False
            case StormAudioResponses.ZONES_PROFILES_LIST_X:
                zone_id, profile_id, name, active, *_tail = _parse_values(
                    fix_json(payload)
                )
                zone = attributes.zones.get(zone_id)
                if zone is not None:
                    zone.profiles[name] = profile_id
                    if active:
                        zone.profile_id = profile_id
                return False
            case _ if prefix in _ZONE_VALUE_RESPONSES:
                attribute, convert = _ZONE_VALUE_RESPONSES[prefix]
                zone_id, value, *_tail = _parse_values(payload)
                zone = attributes.zones.get(zone_id)
                if zone is None:
                    return False
                setattr(zone, attribute, convert(value))
            case _:
                return False

        return True

    def _apply_zone_list_entry(self, payload: str) -> None:
        """Apply an entry of the zone list, e.g. '[1, "Zone2", 2000, 1, 0, -75, ...]'."""
        (
            zone_id,
            name,
            _layout,
            _type,
            use_zone2_source,
            volume,
            _delay,
            eq,
            _lipsync,
            _mode,
            muted,
            loudness_mode_id,
            _av_zones,
            bass,
            treble,
            *_tail,
        ) = _parse_values(fix_json(payload))
        zone = self.device_attributes.zones.setdefault(zone_id, ZoneAttributes())
        zone.name = name
        zone.use_zone2_source = bool(use_zone2_source)
        zone.volume = _zone_volume(volume)
        zone.eq = bool(eq)
        zone.muted = bool(muted)
        zone.loudness_mode_id = loudness_mode_id
        zone.bass = bass
        zone.treble = treble
        self._listed_zones[name] = zone_id

    def _finish_zone_list(self) -> None:
        """Drop the zones missing from the list and register entities for new ones."""
        zones = self.device_attributes.zones
        listed_zone_ids = set(self._listed_zones.values())
        for zone_id in [zone_id for zone_id in zones if zone_id not in listed_zone_ids]:
            del zones[zone_id]

        if self._listed_zones == self._device_config.zones:
            return

        self.update_config(zones=self._listed_zones)
        # Zone entities are created from the persisted zones, so they also exist
        # while the processor is unreachable; register the ones of new zones now.
        if self.driver is not None:
            self.driver.register_available_entities(self._device_config, self)

    async def _send_command(self, command: str) -> None:
        """Send a command to the device."""
        if not self._connection:
            _LOG.error("[%s] Cannot send command, not connected", self.log_id)
            return

        await self._client.send_command(self._connection, command)

    async def _send_and_wait(
        self,
        *commands: str,
        response: str,
        timeout: float = 5.0,
        prefix_match: bool = False,
    ) -> str | None:
        """Send one or more commands and wait for the expected response."""
        if not self._connection:
            _LOG.error("[%s] Cannot send command, not connected", self.log_id)
            return None

        return await self._client.send_commands_and_wait(
            self._connection, commands, response, timeout, prefix_match
        )

    async def _send_and_wait_for_value(
        self, command: str, response_prefix: str
    ) -> str | None:
        """Send a command and wait for the value response starting with the prefix."""
        return await self._send_and_wait(
            command, response=response_prefix, prefix_match=True
        )

    async def _set_tone_control(
        self, command_format: str, response_prefix: str, value: int
    ) -> None:
        """Set a tone control to the given value in dB, clamped to the valid range."""
        sanitized_value = max(MIN_TONE_CONTROL, min(MAX_TONE_CONTROL, int(value)))
        await self._send_and_wait_for_value(
            command_format.format(sanitized_value), response_prefix
        )

    def _update_attributes(self) -> None:
        """Update the device attributes via an event."""
        self.push_update()

    async def power_on(self) -> None:
        """Power on the StormAudio processor."""
        await self._send_and_wait(
            StormAudioCommands.POWER_ON,
            StormAudioCommands.PROC_STATE,
            response=StormAudioResponses.PROC_STATE_ON,
            timeout=MAX_TIME_OUT,
        )

    async def power_off(self) -> None:
        """Power off the StormAudio processor."""
        await self._send_and_wait(
            StormAudioCommands.POWER_OFF,
            StormAudioCommands.PROC_STATE,
            response=StormAudioResponses.PROC_STATE_OFF,
            timeout=MAX_TIME_OUT,
        )

    async def power_toggle(self) -> None:
        """Toggle the power of the StormAudio processor."""
        expected_response = (
            StormAudioResponses.PROC_STATE_OFF
            if self.state == StormAudioStates.ON
            else StormAudioResponses.PROC_STATE_ON
        )

        await self._send_and_wait(
            StormAudioCommands.POWER_TOGGLE,
            StormAudioCommands.PROC_STATE,
            response=expected_response,
            timeout=MAX_TIME_OUT,
        )

    async def mute_on(self) -> None:
        """Mute the StormAudio processor."""
        await self._send_and_wait(
            StormAudioCommands.MUTE_ON, response=StormAudioResponses.MUTE_ON
        )

    async def mute_off(self) -> None:
        """Unmute the StormAudio processor."""
        await self._send_and_wait(
            StormAudioCommands.MUTE_OFF, response=StormAudioResponses.MUTE_OFF
        )

    async def mute_toggle(self) -> None:
        """Toggle mute of the StormAudio processor."""
        await self._send_command(StormAudioCommands.MUTE_TOGGLE)

    async def volume_x(self, volume: int) -> None:
        """Set the volume of the StormAudio processor."""
        # The UC remotes only support absolute volume scales for now.
        # That's why we need to convert the relative values from the ISPs.
        sanitized_volume = max(MIN_VOLUME, min(MAX_VOLUME, int(volume)))
        relative_volume = sanitized_volume - MAX_VOLUME
        await self._send_and_wait_for_value(
            StormAudioCommands.VOLUME_X_FORMAT.format(relative_volume),
            StormAudioResponses.VOLUME_X,
        )

    async def volume_up(self) -> None:
        """Increase the volume of the StormAudio processor by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.VOLUME_UP, StormAudioResponses.VOLUME_X
        )

    async def volume_down(self) -> None:
        """Decrease the volume of the StormAudio processor by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.VOLUME_DOWN, StormAudioResponses.VOLUME_X
        )

    async def select_source(self, source: str) -> None:
        """Select the input of the StormAudio processor."""
        source_id = self.device_attributes.sources.get(source)

        if source_id is not None:
            await self._send_and_wait(
                StormAudioCommands.INPUT_X_FORMAT.format(source_id),
                response=StormAudioResponses.INPUT_X_FORMAT.format(source_id),
            )

    async def select_sound_mode(self, mode: str) -> None:
        """Set the surround mode of the StormAudio processor."""
        sound_mode_id = self.device_attributes.upmixer_modes.get(mode)

        if sound_mode_id is not None:
            await self._send_command(
                StormAudioCommands.SURROUND_MODE_X_FORMAT.format(sound_mode_id)
            )

    async def cursor_up(self) -> None:
        """Navigate up."""
        await self._send_and_wait(
            StormAudioCommands.NAV_UP, response=StormAudioResponses.NAV_UP
        )

    async def cursor_down(self) -> None:
        """Navigate down."""
        await self._send_and_wait(
            StormAudioCommands.NAV_DOWN, response=StormAudioResponses.NAV_DOWN
        )

    async def cursor_left(self) -> None:
        """Navigate left."""
        await self._send_and_wait(
            StormAudioCommands.NAV_LEFT, response=StormAudioResponses.NAV_LEFT
        )

    async def cursor_right(self) -> None:
        """Navigate right."""
        await self._send_and_wait(
            StormAudioCommands.NAV_RIGHT, response=StormAudioResponses.NAV_RIGHT
        )

    async def cursor_enter(self) -> None:
        """Enter the selected item."""
        await self._send_and_wait(
            StormAudioCommands.NAV_OK, response=StormAudioResponses.NAV_OK
        )

    async def back(self) -> None:
        """Navigate back."""
        await self._send_and_wait(
            StormAudioCommands.NAV_BACK, response=StormAudioResponses.NAV_BACK
        )

    # --- simple commands ---
    async def preset_next(self) -> None:
        """Set the next preset."""
        await self._send_command(StormAudioCommands.PRESET_NEXT)

    async def preset_prev(self) -> None:
        """Set the previous preset."""
        await self._send_command(StormAudioCommands.PRESET_PREV)

    async def loudness_off(self) -> None:
        """Set the loudness to off."""
        await self._send_and_wait(
            StormAudioCommands.LOUDNESS_OFF, response=StormAudioResponses.LOUDNESS_OFF
        )

    async def loudness_low(self) -> None:
        """Set the loudness to low."""
        await self._send_and_wait(
            StormAudioCommands.LOUDNESS_LOW, response=StormAudioResponses.LOUDNESS_LOW
        )

    async def loudness_medium(self) -> None:
        """Set the loudness to medium."""
        await self._send_and_wait(
            StormAudioCommands.LOUDNESS_MEDIUM,
            response=StormAudioResponses.LOUDNESS_MEDIUM,
        )

    async def loudness_full(self) -> None:
        """Set the loudness to full."""
        await self._send_and_wait(
            StormAudioCommands.LOUDNESS_FULL, response=StormAudioResponses.LOUDNESS_FULL
        )

    async def loudness_x(self, loudness_name: str) -> None:
        """Set the loudness to the setting with the given name."""
        loudness_mode_id = _id_for_name(
            self.device_attributes.loudness_modes, loudness_name
        )

        if loudness_mode_id is not None:
            await self._send_and_wait(
                StormAudioCommands.LOUDNESS_X_FORMAT.format(loudness_mode_id),
                response=StormAudioResponses.LOUDNESS_X_FORMAT.format(loudness_mode_id),
            )

    async def bass_up(self) -> None:
        """Increase the bass by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.BASS_UP, StormAudioResponses.BASS_X
        )

    async def bass_down(self) -> None:
        """Decrease the bass by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.BASS_DOWN, StormAudioResponses.BASS_X
        )

    async def bass_reset(self) -> None:
        """Reset the bass."""
        await self._send_and_wait_for_value(
            StormAudioCommands.BASS_RESET, StormAudioResponses.BASS_X
        )

    async def bass_x(self, bass: int) -> None:
        """Set the bass to the given value in dB."""
        await self._set_tone_control(
            StormAudioCommands.BASS_X_FORMAT, StormAudioResponses.BASS_X, bass
        )

    async def treble_up(self) -> None:
        """Increase the treble by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.TREBLE_UP, StormAudioResponses.TREBLE_X
        )

    async def treble_down(self) -> None:
        """Decrease the treble by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.TREBLE_DOWN, StormAudioResponses.TREBLE_X
        )

    async def treble_reset(self) -> None:
        """Reset the treble."""
        await self._send_and_wait_for_value(
            StormAudioCommands.TREBLE_RESET, StormAudioResponses.TREBLE_X
        )

    async def treble_x(self, treble: int) -> None:
        """Set the treble to the given value in dB."""
        await self._set_tone_control(
            StormAudioCommands.TREBLE_X_FORMAT, StormAudioResponses.TREBLE_X, treble
        )

    async def brightness_up(self) -> None:
        """Increase the brightness by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.BRIGHTNESS_UP, StormAudioResponses.BRIGHTNESS_X
        )

    async def brightness_down(self) -> None:
        """Decrease the brightness by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.BRIGHTNESS_DOWN, StormAudioResponses.BRIGHTNESS_X
        )

    async def brightness_reset(self) -> None:
        """Reset the brightness."""
        await self._send_and_wait_for_value(
            StormAudioCommands.BRIGHTNESS_RESET, StormAudioResponses.BRIGHTNESS_X
        )

    async def brightness_x(self, brightness: int) -> None:
        """Set the brightness to the given value in dB."""
        await self._set_tone_control(
            StormAudioCommands.BRIGHTNESS_X_FORMAT,
            StormAudioResponses.BRIGHTNESS_X,
            brightness,
        )

    async def center_enhance_up(self) -> None:
        """Increase the center enhancement by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.CENTER_ENHANCE_UP, StormAudioResponses.CENTER_ENHANCE_X
        )

    async def center_enhance_down(self) -> None:
        """Decrease the center enhancement by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.CENTER_ENHANCE_DOWN, StormAudioResponses.CENTER_ENHANCE_X
        )

    async def center_enhance_reset(self) -> None:
        """Reset the center enhancement."""
        await self._send_and_wait_for_value(
            StormAudioCommands.CENTER_ENHANCE_RESET,
            StormAudioResponses.CENTER_ENHANCE_X,
        )

    async def center_enhance_x(self, center_enhance: int) -> None:
        """Set the center enhancement to the given value in dB."""
        await self._set_tone_control(
            StormAudioCommands.CENTER_ENHANCE_X_FORMAT,
            StormAudioResponses.CENTER_ENHANCE_X,
            center_enhance,
        )

    async def surround_enhance_up(self) -> None:
        """Increase the surround enhancement by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.SURROUND_ENHANCE_UP,
            StormAudioResponses.SURROUND_ENHANCE_X,
        )

    async def surround_enhance_down(self) -> None:
        """Decrease the surround enhancement by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.SURROUND_ENHANCE_DOWN,
            StormAudioResponses.SURROUND_ENHANCE_X,
        )

    async def surround_enhance_reset(self) -> None:
        """Reset the surround enhancement."""
        await self._send_and_wait_for_value(
            StormAudioCommands.SURROUND_ENHANCE_RESET,
            StormAudioResponses.SURROUND_ENHANCE_X,
        )

    async def surround_enhance_x(self, surround_enhance: int) -> None:
        """Set the surround enhancement to the given value in dB."""
        await self._set_tone_control(
            StormAudioCommands.SURROUND_ENHANCE_X_FORMAT,
            StormAudioResponses.SURROUND_ENHANCE_X,
            surround_enhance,
        )

    async def lfe_enhance_up(self) -> None:
        """Increase the LFE enhancement by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.LFE_ENHANCE_UP, StormAudioResponses.LFE_ENHANCE_X
        )

    async def lfe_enhance_down(self) -> None:
        """Decrease the LFE enhancement by 1dB."""
        await self._send_and_wait_for_value(
            StormAudioCommands.LFE_ENHANCE_DOWN, StormAudioResponses.LFE_ENHANCE_X
        )

    async def lfe_enhance_reset(self) -> None:
        """Reset the LFE enhancement."""
        await self._send_and_wait_for_value(
            StormAudioCommands.LFE_ENHANCE_RESET, StormAudioResponses.LFE_ENHANCE_X
        )

    async def lfe_enhance_x(self, lfe_enhance: int) -> None:
        """Set the LFE enhancement to the given value in dB."""
        await self._set_tone_control(
            StormAudioCommands.LFE_ENHANCE_X_FORMAT,
            StormAudioResponses.LFE_ENHANCE_X,
            lfe_enhance,
        )

    async def dolby_mode_x(self, dolby_mode_name: str) -> None:
        """Set the Dolby mode to the mode with the given name."""
        dolby_mode_id = _id_for_name(
            self.device_attributes.dolby_modes, dolby_mode_name
        )

        if dolby_mode_id is not None:
            await self._send_and_wait(
                StormAudioCommands.DOLBY_MODE_X_FORMAT.format(dolby_mode_id),
                response=StormAudioResponses.DOLBY_MODE_X_FORMAT.format(dolby_mode_id),
            )

    async def dolby_mode_off(self) -> None:
        """Set the Dolby mode to off mode."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_MODE_OFF,
            response=StormAudioResponses.DOLBY_MODE_OFF,
        )

    async def dolby_mode_movie(self) -> None:
        """Set the Dolby mode to movie mode."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_MODE_MOVIE,
            response=StormAudioResponses.DOLBY_MODE_MOVIE,
        )

    async def dolby_mode_music(self) -> None:
        """Set the Dolby mode to music mode."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_MODE_MUSIC,
            response=StormAudioResponses.DOLBY_MODE_MUSIC,
        )

    async def dolby_mode_night(self) -> None:
        """Set the Dolby mode to night mode."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_MODE_NIGHT,
            response=StormAudioResponses.DOLBY_MODE_NIGHT,
        )

    async def storm_xt_on(self) -> None:
        """Set the StormXT mode to on."""
        await self._send_command(StormAudioCommands.STORM_XT_ON)

    async def storm_xt_off(self) -> None:
        """Set the StormXT mode to off."""
        await self._send_command(StormAudioCommands.STORM_XT_OFF)

    async def storm_xt_toggle(self) -> None:
        """Toggle the StormXT mode."""
        await self._send_command(StormAudioCommands.STORM_XT_TOGGLE)

    async def storm_xt_x(self, storm_xt_name: str) -> None:
        """Set the StormXT mode to the setting with the given name."""
        storm_xt_active = _id_for_name(
            self.device_attributes.storm_xt_modes, storm_xt_name
        )

        if storm_xt_active is not None:
            await (self.storm_xt_on() if storm_xt_active else self.storm_xt_off())

    async def imax_mode_x(self, imax_mode_name: str) -> None:
        """Set the IMAX mode to the mode with the given name."""
        imax_mode_id = self.device_attributes.imax_modes.get(imax_mode_name)

        # Fire-and-forget, since the ISP answers "ssp.IMAXMode.on" with "auto".
        if imax_mode_id is not None:
            await self._send_command(
                StormAudioCommands.IMAX_MODE_X_FORMAT.format(imax_mode_id)
            )

    async def auro_preset_small(self) -> None:
        """Set the Auro-Matic preset to "small"."""
        await self._send_command(StormAudioCommands.AURO_PRESET_SMALL)

    async def auro_preset_medium(self) -> None:
        """Set the Auro-Matic preset to "medium"."""
        await self._send_command(StormAudioCommands.AURO_PRESET_MEDIUM)

    async def auro_preset_large(self) -> None:
        """Set the Auro-Matic preset to "large"."""
        await self._send_command(StormAudioCommands.AURO_PRESET_LARGE)

    async def auro_preset_speech(self) -> None:
        """Set the Auro-Matic preset to "speech"."""
        await self._send_command(StormAudioCommands.AURO_PRESET_SPEECH)

    async def auro_preset_x(self, auro_preset_name: str) -> None:
        """Set the Auro-Matic preset to the given value."""
        auro_preset_id = self.device_attributes.auro_presets.get(auro_preset_name)

        if auro_preset_id is not None:
            await self._send_command(
                StormAudioCommands.AURO_PRESET_X_FORMAT.format(auro_preset_id)
            )

    async def auro_strength_x(self, auro_strength: int) -> None:
        """Set the Auro-Matic strength to the given value."""
        if int(auro_strength) in self.device_attributes.auro_strength_list:
            await self._send_command(
                StormAudioCommands.AURO_STRENGTH_X_FORMAT.format(auro_strength)
            )
        else:
            _LOG.error(
                "[%s] Invalid Auro-Matic strength: %s", self.log_id, auro_strength
            )

    async def dolby_center_spread_on(self) -> None:
        """Set the Dolby Center Spread to on."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_CENTER_SPREAD_ON,
            response=StormAudioResponses.DOLBY_CENTER_SPREAD_ON,
        )

    async def dolby_center_spread_off(self) -> None:
        """Set the Dolby Center Spread to off."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_CENTER_SPREAD_OFF,
            response=StormAudioResponses.DOLBY_CENTER_SPREAD_OFF,
        )

    async def dolby_center_spread_toggle(self) -> None:
        """Toggle the Dolby Center Spread."""
        await self._send_command(StormAudioCommands.DOLBY_CENTER_SPREAD_TOGGLE)

    async def dolby_virtualizer_on(self) -> None:
        """Set the Dolby Virtualizer to on."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_VIRTUALIZER_ON,
            response=StormAudioResponses.DOLBY_VIRTUALIZER_ON,
        )

    async def dolby_virtualizer_off(self) -> None:
        """Set the Dolby Virtualizer to off."""
        await self._send_and_wait(
            StormAudioCommands.DOLBY_VIRTUALIZER_OFF,
            response=StormAudioResponses.DOLBY_VIRTUALIZER_OFF,
        )

    async def dolby_virtualizer_toggle(self) -> None:
        """Toggle the Dolby Virtualizer."""
        await self._send_command(StormAudioCommands.DOLBY_VIRTUALIZER_TOGGLE)

    async def dts_dialog_norm_on(self) -> None:
        """Set the DTS Dialog Normalization to on."""
        await self._send_and_wait(
            StormAudioCommands.DTS_DIALOG_NORM_ON,
            response=StormAudioResponses.DTS_DIALOG_NORM_ON,
        )

    async def dts_dialog_norm_off(self) -> None:
        """Set the DTS Dialog Normalization to off."""
        await self._send_and_wait(
            StormAudioCommands.DTS_DIALOG_NORM_OFF,
            response=StormAudioResponses.DTS_DIALOG_NORM_OFF,
        )

    async def dts_dialog_norm_toggle(self) -> None:
        """Toggle the DTS Dialog Normalization."""
        await self._send_command(StormAudioCommands.DTS_DIALOG_NORM_TOGGLE)

    # --- Custom commands from the Remote entity ---
    async def preset_x(self, preset_name: str) -> None:
        """Select a preset by name."""
        preset_id = self.device_attributes.presets.get(preset_name)

        if preset_id is not None:
            await self._send_and_wait(
                StormAudioCommands.PRESET_X_FORMAT.format(preset_id),
                response=StormAudioResponses.PRESET_X_FORMAT.format(preset_id),
            )

    async def custom_command(self, command: str) -> None:
        """Send any of the ISP's supported Telnet commands to the device."""
        await self._send_command(command)
