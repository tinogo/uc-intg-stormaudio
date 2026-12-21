"""Helpers shared by the tests."""

import asyncio
from typing import NamedTuple
from unittest.mock import MagicMock

from uc_intg_stormaudio.const import SimpleCommands
from uc_intg_stormaudio.device import StormAudioDevice
from uc_intg_stormaudio.device_attributes import StormAudioDeviceAttributes


class DeviceUnderTest(NamedTuple):
    device: StormAudioDevice
    loop: asyncio.AbstractEventLoop
    push_update: MagicMock
    update_config: MagicMock

    @property
    def attributes(self) -> StormAudioDeviceAttributes:
        return self.device.device_attributes

    def handle(self, *messages: str) -> None:
        for message in messages:
            self.device._handle_message(message)


# The device command that each simple command is expected to call.
SIMPLE_COMMAND_METHODS = {
    SimpleCommands.VOLUME_UP: "volume_up",
    SimpleCommands.VOLUME_DOWN: "volume_down",
    SimpleCommands.MUTE_ON: "mute_on",
    SimpleCommands.MUTE_OFF: "mute_off",
    SimpleCommands.MUTE_TOGGLE: "mute_toggle",
    SimpleCommands.CURSOR_UP: "cursor_up",
    SimpleCommands.CURSOR_DOWN: "cursor_down",
    SimpleCommands.CURSOR_LEFT: "cursor_left",
    SimpleCommands.CURSOR_RIGHT: "cursor_right",
    SimpleCommands.CURSOR_ENTER: "cursor_enter",
    SimpleCommands.BACK: "back",
    SimpleCommands.PRESET_NEXT: "preset_next",
    SimpleCommands.PRESET_PREV: "preset_prev",
    SimpleCommands.LOUDNESS_OFF: "loudness_off",
    SimpleCommands.LOUDNESS_LOW: "loudness_low",
    SimpleCommands.LOUDNESS_MEDIUM: "loudness_medium",
    SimpleCommands.LOUDNESS_FULL: "loudness_full",
    SimpleCommands.BASS_UP: "bass_up",
    SimpleCommands.BASS_DOWN: "bass_down",
    SimpleCommands.BASS_RESET: "bass_reset",
    SimpleCommands.TREBLE_UP: "treble_up",
    SimpleCommands.TREBLE_DOWN: "treble_down",
    SimpleCommands.TREBLE_RESET: "treble_reset",
    SimpleCommands.BRIGHTNESS_UP: "brightness_up",
    SimpleCommands.BRIGHTNESS_DOWN: "brightness_down",
    SimpleCommands.BRIGHTNESS_RESET: "brightness_reset",
    SimpleCommands.CENTER_ENHANCE_UP: "center_enhance_up",
    SimpleCommands.CENTER_ENHANCE_DOWN: "center_enhance_down",
    SimpleCommands.CENTER_ENHANCE_RESET: "center_enhance_reset",
    SimpleCommands.SURROUND_ENHANCE_UP: "surround_enhance_up",
    SimpleCommands.SURROUND_ENHANCE_DOWN: "surround_enhance_down",
    SimpleCommands.SURROUND_ENHANCE_RESET: "surround_enhance_reset",
    SimpleCommands.LFE_ENHANCE_UP: "lfe_enhance_up",
    SimpleCommands.LFE_ENHANCE_DOWN: "lfe_enhance_down",
    SimpleCommands.LFE_ENHANCE_RESET: "lfe_enhance_reset",
    SimpleCommands.DOLBY_OFF: "dolby_mode_off",
    SimpleCommands.DOLBY_MOVIE: "dolby_mode_movie",
    SimpleCommands.DOLBY_MUSIC: "dolby_mode_music",
    SimpleCommands.DOLBY_NIGHT: "dolby_mode_night",
    SimpleCommands.STORM_XT_ON: "storm_xt_on",
    SimpleCommands.STORM_XT_OFF: "storm_xt_off",
    SimpleCommands.STORM_XT_TOGGLE: "storm_xt_toggle",
    SimpleCommands.AURO_PRESET_SMALL: "auro_preset_small",
    SimpleCommands.AURO_PRESET_MEDIUM: "auro_preset_medium",
    SimpleCommands.AURO_PRESET_LARGE: "auro_preset_large",
    SimpleCommands.AURO_PRESET_SPEECH: "auro_preset_speech",
    SimpleCommands.DOLBY_CENTER_SPREAD_ON: "dolby_center_spread_on",
    SimpleCommands.DOLBY_CENTER_SPREAD_OFF: "dolby_center_spread_off",
    SimpleCommands.DOLBY_CENTER_SPREAD_TOGGLE: "dolby_center_spread_toggle",
    SimpleCommands.DOLBY_VIRTUALIZER_ON: "dolby_virtualizer_on",
    SimpleCommands.DOLBY_VIRTUALIZER_OFF: "dolby_virtualizer_off",
    SimpleCommands.DOLBY_VIRTUALIZER_TOGGLE: "dolby_virtualizer_toggle",
    SimpleCommands.DTS_DIALOG_NORM_ON: "dts_dialog_norm_on",
    SimpleCommands.DTS_DIALOG_NORM_OFF: "dts_dialog_norm_off",
    SimpleCommands.DTS_DIALOG_NORM_TOGGLE: "dts_dialog_norm_toggle",
}
