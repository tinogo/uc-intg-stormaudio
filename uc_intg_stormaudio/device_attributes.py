"""
Device attributes for the Integration.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

from dataclasses import dataclass, field
from typing import ClassVar

from uc_intg_stormaudio.const import StormAudioStates, UpmixerMode


def _key_for_value[K, V](mapping: dict[K, V], value: V | None) -> K | None:
    """Return the first key mapped to the given value, or None if not found."""
    if value is None:
        return None
    return next((key for key, val in mapping.items() if val == value), None)


@dataclass(slots=True)
class HdmiOutput:
    """Video stream information of an HDMI output."""

    input_name: str | None = None
    timing: str | None = None
    copy_protection: str | None = None
    color_space: str | None = None
    color_depth: str | None = None
    mode: str | None = None
    hdr: str | None = None


LOUDNESS_MODES: dict[int, str] = {
    0: "Off",
    1: "Low",
    2: "Medium",
    3: "Full",
}


@dataclass
class ZoneAttributes:
    """State of a zone (e.g. Zone2 or a headphone zone) of the StormAudio ISP."""

    name: str = ""
    bass: int = 0
    eq: bool = False
    loudness_mode_id: int | None = None
    muted: bool = False
    profiles: dict[str, int] = field(default_factory=dict)
    profile_id: int | None = None
    treble: int = 0
    use_zone2_source: bool = False
    volume: int = 0

    @property
    def loudness(self) -> str | None:
        """Returns the current loudness setting of the zone."""
        return LOUDNESS_MODES.get(self.loudness_mode_id)

    @property
    def profile(self) -> str | None:
        """Returns the active audio profile of the zone."""
        return _key_for_value(self.profiles, self.profile_id)

    @property
    def profile_list(self) -> list[str]:
        """Returns a list of the audio profiles of the zone."""
        return list(self.profiles.keys())


@dataclass
class StormAudioDeviceAttributes:
    """
    Device attributes dataclass.

    This dataclass holds all the current state of our StormAudio ISP.
    """

    # Fixed lookup tables of the StormAudio protocol (not part of the state).
    auro_presets: ClassVar[dict[str, int]] = {
        "Small": 0,
        "Medium": 1,
        "Large": 2,
        "Speech": 3,
    }
    auro_strength_list: ClassVar[list[int]] = list(range(16))
    dolby_modes: ClassVar[dict[int, str]] = {
        0: "Off",
        1: "Movie",
        2: "Music",
        3: "Night",
    }
    imax_modes: ClassVar[dict[str, str]] = {
        "Off": "off",
        "On": "on",
        "Auto": "auto",
    }
    loudness_modes: ClassVar[dict[int, str]] = LOUDNESS_MODES
    storm_xt_modes: ClassVar[dict[bool, str]] = {False: "Off", True: "On"}
    upmixer_modes: ClassVar[dict[str, int]] = {
        "Native": UpmixerMode.NATIVE,
        "Stereo Downmix": UpmixerMode.STEREO_DOWNMIX,
        "Dolby Surround": UpmixerMode.DOLBY_SURROUND,
        "DTS Neural:X": UpmixerMode.DTS_NEURAL_X,
        "Auro-Matic": UpmixerMode.AURO_MATIC,
    }

    actual_upmixer_mode_id: int | None = None
    audio_format: str | None = None
    audio_sample_rate: str | None = None
    audio_stream: str | None = None
    auro_preset_id: int | None = None
    auro_strength: int | None = None
    bass: int = 0
    brightness: int = 0
    center_enhance: int = 0
    dolby_mode_id: int | None = None
    dolby_center_spread: bool = False
    dolby_virtualizer: bool = False
    dts_dialog_norm: bool = False
    hdmi_1: HdmiOutput = field(default_factory=HdmiOutput)
    hdmi_2: HdmiOutput = field(default_factory=HdmiOutput)
    imax_mode_id: str | None = None
    lfe_enhance: int = 0
    loudness_mode_id: int | None = None
    muted: bool = False
    presets: dict[str, int] = field(default_factory=dict)
    preset_id: int | None = None
    sources: dict[str, int] = field(default_factory=dict)
    source_id: int | None = None
    state: StormAudioStates = StormAudioStates.UNKNOWN
    storm_xt_active: bool = False
    surround_enhance: int = 0
    treble: int = 0
    upmixer_mode_id: int | None = None
    volume: int = 0
    zones: dict[int, ZoneAttributes] = field(default_factory=dict)

    @property
    def auro_preset(self) -> str | None:
        """Returns the current Auro-Matic preset."""
        return _key_for_value(self.auro_presets, self.auro_preset_id)

    @property
    def auro_preset_list(self) -> list[str]:
        """Returns a list of the Auro-Matic presets."""
        return list(self.auro_presets.keys())

    @property
    def dolby_mode(self) -> str | None:
        """Returns the current dolby mode setting."""
        return self.dolby_modes.get(self.dolby_mode_id)

    @property
    def dolby_mode_list(self) -> list[str]:
        """Returns a list of the Dolby modes."""
        return list(self.dolby_modes.values())

    @property
    def imax_mode(self) -> str | None:
        """Returns the current IMAX mode."""
        return _key_for_value(self.imax_modes, self.imax_mode_id)

    @property
    def imax_mode_list(self) -> list[str]:
        """Returns a list of the IMAX modes."""
        return list(self.imax_modes.keys())

    @property
    def loudness(self) -> str | None:
        """Returns the current loudness setting."""
        return self.loudness_modes.get(self.loudness_mode_id)

    @property
    def loudness_list(self) -> list[str]:
        """Returns a list of the loudness settings."""
        return list(self.loudness_modes.values())

    @property
    def preset(self) -> str | None:
        """Returns the current preset."""
        return _key_for_value(self.presets, self.preset_id)

    @property
    def preset_list(self) -> list[str]:
        """Returns a list of the available presets."""
        return list(self.presets.keys())

    @property
    def sound_mode_list(self) -> list[str]:
        """Returns a list of the available sound modes."""
        return list(self.upmixer_modes.keys())

    @property
    def sound_mode(self) -> str | None:
        """Returns the current sound mode."""
        return _key_for_value(self.upmixer_modes, self.upmixer_mode_id)

    @property
    def actual_sound_mode(self) -> str | None:
        """Returns the current actual sound mode."""
        return _key_for_value(self.upmixer_modes, self.actual_upmixer_mode_id)

    @property
    def storm_xt(self) -> str:
        """Returns the current StormXT setting."""
        return self.storm_xt_modes[self.storm_xt_active]

    @property
    def storm_xt_list(self) -> list[str]:
        """Returns a list of the StormXT settings."""
        return list(self.storm_xt_modes.values())

    @property
    def source_list(self) -> list[str]:
        """Returns a list of the available input sources."""
        return list(self.sources.keys())

    @property
    def source(self) -> str | None:
        """Returns the current source."""
        return _key_for_value(self.sources, self.source_id)

    @property
    def is_auro_upmixer_active(self) -> bool:
        """Return whether the Auro-Matic upmixer is currently active."""
        return self.actual_upmixer_mode_id == UpmixerMode.AURO_MATIC

    @property
    def is_dts_or_imax_stream(self) -> bool:
        """Return whether the current audio stream is a DTS or an IMAX stream."""
        stream = self.audio_stream or ""
        return "DTS" in stream or "IMAX" in stream

    @property
    def is_imax_stream(self) -> bool:
        """Return whether the current audio stream is an IMAX stream."""
        return "IMAX" in (self.audio_stream or "")

    @property
    def is_dolby_upmixer_active(self) -> bool:
        """Return whether the Dolby Surround upmixer is currently active."""
        return self.actual_upmixer_mode_id == UpmixerMode.DOLBY_SURROUND
