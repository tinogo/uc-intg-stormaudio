"""Tests for parsing the response messages of a StormAudio device."""

from operator import attrgetter
from typing import Any

import pytest

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates


@pytest.mark.parametrize(
    ("message", "attribute", "expected"),
    [
        ("ssp.vol.[-55.0]", "volume", 45),
        ("ssp.vol.[-55.5]", "volume", 45),
        ("ssp.vol.[0.0]", "volume", 100),
        ("ssp.bass.[-3]", "bass", -3),
        ("ssp.treble.[2]", "treble", 2),
        ("ssp.brightness.[4]", "brightness", 4),
        ("ssp.c_en.[-1]", "center_enhance", -1),
        ("ssp.s_en.[5]", "surround_enhance", 5),
        ("ssp.lfe_en.[-6]", "lfe_enhance", -6),
        ("ssp.loudness.[2]", "loudness_mode_id", 2),
        ("ssp.dolbymode.[3]", "dolby_mode_id", 3),
        ("ssp.surroundmode.[4]", "upmixer_mode_id", 4),
        ("ssp.allowedmode.[2]", "actual_upmixer_mode_id", 2),
        ("ssp.auropreset.[1]", "auro_preset_id", 1),
        ("ssp.aurostrength.[12]", "auro_strength", 12),
        ("ssp.input.[3]", "source_id", 3),
        ("ssp.preset.[247]", "preset_id", 247),
        ("ssp.stream.[Dolby Atmos]", "audio_stream", "Dolby Atmos"),
        ("ssp.stream.[None]", "audio_stream", "None"),
        ("ssp.format.[7.1.4]", "audio_format", "7.1.4"),
        ("ssp.fs.[48 kHz]", "audio_sample_rate", "48 kHz"),
        ("ssp.fs.[]", "audio_sample_rate", ""),
        ('ssp.hdmi1.input.["HDMI 1"]', "hdmi_1.input_name", "HDMI 1"),
        ('ssp.hdmi1.timing.["3840x2160@59Hz"]', "hdmi_1.timing", "3840x2160@59Hz"),
        ('ssp.hdmi1.cp.["HDCP 2.2"]', "hdmi_1.copy_protection", "HDCP 2.2"),
        ('ssp.hdmi1.colorspace.["ITU-R BT.709"]', "hdmi_1.color_space", "ITU-R BT.709"),
        ('ssp.hdmi1.colordepth.["8 bit"]', "hdmi_1.color_depth", "8 bit"),
        ('ssp.hdmi1.mode.["YUV444"]', "hdmi_1.mode", "YUV444"),
        ('ssp.hdmi1.hdr.["SDR"]', "hdmi_1.hdr", "SDR"),
        ('ssp.hdmi2.input.["HDMI 3"]', "hdmi_2.input_name", "HDMI 3"),
        ('ssp.hdmi2.timing.["1920x1080@50Hz"]', "hdmi_2.timing", "1920x1080@50Hz"),
        ('ssp.hdmi2.cp.["HDCP 1.4"]', "hdmi_2.copy_protection", "HDCP 1.4"),
        (
            'ssp.hdmi2.colorspace.["ITU-R BT.2020"]',
            "hdmi_2.color_space",
            "ITU-R BT.2020",
        ),
        ('ssp.hdmi2.colordepth.["10 bit"]', "hdmi_2.color_depth", "10 bit"),
        ('ssp.hdmi2.mode.["YUV422"]', "hdmi_2.mode", "YUV422"),
        ('ssp.hdmi2.hdr.["HDR10"]', "hdmi_2.hdr", "HDR10"),
    ],
)
def test_value_response(
    isp: DeviceUnderTest, message: str, attribute: str, expected: Any
) -> None:
    isp.handle(message)

    assert attrgetter(attribute)(isp.attributes) == expected
    isp.push_update.assert_called_once()


@pytest.mark.parametrize(
    ("on_message", "off_message", "attribute"),
    [
        ("ssp.mute.on", "ssp.mute.off", "muted"),
        ("ssp.stormxt.on", "ssp.stormxt.off", "storm_xt_active"),
        ("ssp.cspread.on", "ssp.cspread.off", "dolby_center_spread"),
        ("ssp.dolbyvirtualizer.on", "ssp.dolbyvirtualizer.off", "dolby_virtualizer"),
    ],
)
def test_on_off_response(
    isp: DeviceUnderTest, on_message: str, off_message: str, attribute: str
) -> None:
    isp.handle(on_message)
    assert getattr(isp.attributes, attribute) is True

    isp.handle(off_message)
    assert getattr(isp.attributes, attribute) is False

    assert isp.push_update.call_count == 2


@pytest.mark.parametrize(
    ("message", "expected_state"),
    [
        ("ssp.procstate.[0]", StormAudioStates.OFF),
        ("ssp.procstate.[1]", StormAudioStates.OFF),
        ("ssp.procstate.[2]", StormAudioStates.ON),
    ],
)
def test_processor_state(
    isp: DeviceUnderTest, message: str, expected_state: StormAudioStates
) -> None:
    isp.handle(message)

    assert isp.device.state == expected_state
    isp.push_update.assert_called_once()


def test_processor_state_turns_off_again(isp: DeviceUnderTest) -> None:
    isp.handle("ssp.procstate.[2]", "ssp.procstate.[1]")

    assert isp.device.state == StormAudioStates.OFF


def test_hdmi_outputs_are_tracked_separately(isp: DeviceUnderTest) -> None:
    isp.handle(
        'ssp.hdmi1.input.["HDMI 1"]',
        'ssp.hdmi2.input.["HDMI 3"]',
        'ssp.hdmi2.hdr.["HDR10"]',
    )

    assert isp.attributes.hdmi_1.input_name == "HDMI 1"
    assert isp.attributes.hdmi_2.input_name == "HDMI 3"
    assert isp.attributes.hdmi_2.hdr == "HDR10"
    assert isp.attributes.hdmi_1.hdr is None


def test_input_list_is_collected_and_persisted(isp: DeviceUnderTest) -> None:
    isp.attributes.sources = {"Old": 99}

    isp.handle(
        "ssp.input.start",
        'ssp.input.list.["BD-Player", 1, 1, 1, 0, 0, 0.0, 0]',
        'ssp.input.list.["My "Best" TV", 8, 0, 23, 0, 0, 0.0, 0]',
    )
    isp.push_update.assert_not_called()

    isp.handle("ssp.input.end")
    isp.push_update.assert_called_once()

    isp.handle("ssp.input.[8]")

    expected_sources = {"BD-Player": 1, 'My "Best" TV': 8}
    assert isp.attributes.sources == expected_sources
    isp.update_config.assert_called_once_with(sources=expected_sources)
    assert isp.attributes.source == 'My "Best" TV'


def test_preset_list_is_collected_and_persisted(isp: DeviceUnderTest) -> None:
    isp.attributes.presets = {"Old": 99}

    isp.handle(
        "ssp.preset.start",
        'ssp.preset.list.["Default", 175, "["1"]", 0, 0]',
        'ssp.preset.list.["Movie "Night"", 247, "["1", "2"]", 1, 0]',
    )
    isp.push_update.assert_not_called()

    isp.handle("ssp.preset.end")
    isp.push_update.assert_called_once()

    isp.handle("ssp.preset.[247]")

    expected_presets = {"Default": 175, 'Movie "Night"': 247}
    assert isp.attributes.presets == expected_presets
    isp.update_config.assert_called_once_with(presets=expected_presets)
    assert isp.attributes.preset == 'Movie "Night"'


def test_custom_preset_state_does_not_change_the_preset(
    isp: DeviceUnderTest,
) -> None:
    isp.handle("ssp.preset.[247]", "ssp.preset.custom.off")

    assert isp.attributes.preset_id == 247


def test_unknown_preset_id_has_no_preset_name(isp: DeviceUnderTest) -> None:
    isp.attributes.presets = {"Default": 175}

    isp.handle("ssp.preset.[247]")

    assert isp.attributes.preset is None


@pytest.mark.parametrize(
    "message", ["ssp.unknown.[1]", "ssp.inputZone2.[0]", "ssp.dim.off", ""]
)
def test_unknown_messages_are_ignored(isp: DeviceUnderTest, message: str) -> None:
    isp.handle(message)

    isp.push_update.assert_not_called()
