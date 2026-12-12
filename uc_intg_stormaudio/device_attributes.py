"""
Device attributes for the Integration.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

from dataclasses import dataclass, field

from uc_intg_stormaudio.const import StormAudioStates


def _key_for_value(mapping: dict[str, int], value: int | None) -> str | None:
    """Return the first key mapped to the given value, or None if not found."""
    if value is None:
        return None
    return next((key for key, val in mapping.items() if val == value), None)


@dataclass
class StormAudioDeviceAttributes:
    """
    Device attributes dataclass.

    This dataclass holds all the current state of our StormAudio ISP.
    """

    actual_upmixer_mode_id: int | None = None
    audio_format: str | None = None
    audio_sample_rate: str | None = None
    audio_stream: str | None = None
    auro_preset_id: int | None = None
    auro_presets: dict[str, int] = field(
        default_factory=lambda: {
            "Small": 0,
            "Medium": 1,
            "Large": 2,
            "Speech": 3,
        }
    )
    auro_strength: int | None = None
    auro_strength_list: list[int] = field(default_factory=lambda: list(range(16)))
    bass: int = 0
    brightness: int = 0
    center_enhance: int = 0
    dolby_mode_id: int | None = None
    dolby_modes: dict[int, str] = field(
        default_factory=lambda: {
            0: "Off",
            1: "Movie",
            2: "Music",
            3: "Night",
        }
    )
    dolby_center_spread: bool = False
    dolby_virtualizer: bool = False
    hdmi_1: dict[str, str | None] = field(
        default_factory=lambda: {
            "input_name": None,
            "timing": None,
            "copy_protection": None,
            "color_space": None,
            "color_depth": None,
            "mode": None,
            "hdr": None,
        }
    )
    hdmi_2: dict[str, str | None] = field(
        default_factory=lambda: {
            "input_name": None,
            "timing": None,
            "copy_protection": None,
            "color_space": None,
            "color_depth": None,
            "mode": None,
            "hdr": None,
        }
    )
    lfe_enhance: int = 0
    loudness_mode_id: int | None = None
    loudness_modes: dict[int, str] = field(
        default_factory=lambda: {
            0: "Off",
            1: "Low",
            2: "Medium",
            3: "Full",
        }
    )
    muted: bool = False
    presets: dict[str, int] = field(default_factory=dict)
    preset_id: int | None = None
    sources: dict[str, int] = field(default_factory=dict)
    source_id: int | None = None
    state: StormAudioStates = StormAudioStates.UNKNOWN
    storm_xt_active: bool = False
    surround_enhance: int = 0
    treble: int = 0
    upmixer_modes: dict[str, int] = field(
        default_factory=lambda: {
            "Native": 0,
            "Stereo Downmix": 1,
            "Dolby Surround": 2,
            "DTS Neural:X": 3,
            "Auro-Matic": 4,
        }
    )
    upmixer_mode_id: int | None = None
    volume: int = 0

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
    def loudness(self) -> str | None:
        """Returns the current loudness setting."""
        return self.loudness_modes.get(self.loudness_mode_id)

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
    def source_list(self) -> list[str]:
        """Returns a list of the available input sources."""
        return list(self.sources.keys())

    @property
    def source(self) -> str | None:
        """Returns the current source."""
        return _key_for_value(self.sources, self.source_id)
