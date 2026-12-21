"""Tests for parsing the response messages of a StormAudio device."""

from operator import attrgetter
from typing import Any
from unittest.mock import MagicMock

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
        ("ssp.dialognorm.on", "ssp.dialognorm.off", "dts_dialog_norm"),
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


@pytest.mark.parametrize(
    ("message", "expected_mode"),
    [
        ("ssp.IMAXMode.on", "On"),
        ("ssp.IMAXMode.off", "Off"),
        ("ssp.IMAXMode.auto", "Auto"),
    ],
)
def test_imax_mode_response(
    isp: DeviceUnderTest, message: str, expected_mode: str
) -> None:
    isp.handle(message)

    assert isp.attributes.imax_mode == expected_mode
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


ZONE_LIST = (
    "ssp.zones.start",
    'ssp.zones.list.[1, "Digital Zone2", 2000, 1, 1, -75, 0.0, 1, 0, 0, 1, 2, 0, -2, 3, 0, 0, 0]',
    'ssp.zones.list.[4, "My "Kids" Room", 2002, 0, 0, -40.5, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]',
    "ssp.zones.end",
)


def test_zone_list_is_collected_and_persisted(isp: DeviceUnderTest) -> None:
    isp.handle(*ZONE_LIST[:-1])
    isp.push_update.assert_not_called()

    isp.handle(ZONE_LIST[-1])
    isp.push_update.assert_called_once()

    zone2, kids_room = isp.attributes.zones[1], isp.attributes.zones[4]
    assert (zone2.name, zone2.volume, zone2.bass, zone2.treble) == (
        "Digital Zone2",
        25,
        -2,
        3,
    )
    assert (zone2.use_zone2_source, zone2.eq, zone2.muted) == (True, True, True)
    assert zone2.loudness == "Medium"
    assert (kids_room.name, kids_room.volume) == ('My "Kids" Room', 60)
    assert (kids_room.use_zone2_source, kids_room.eq, kids_room.muted) == (
        False,
        False,
        False,
    )
    isp.update_config.assert_called_once_with(
        zones={"Digital Zone2": 1, 'My "Kids" Room': 4}
    )


def test_new_zones_register_their_entities(isp: DeviceUnderTest) -> None:
    driver = MagicMock()
    isp.device._driver = driver

    isp.handle(*ZONE_LIST)

    driver.register_available_entities.assert_called_once_with(
        isp.device.device_config, isp.device
    )


def test_unchanged_zones_are_not_persisted_again(isp: DeviceUnderTest) -> None:
    driver = MagicMock()
    isp.device._driver = driver
    isp.device.device_config.zones = {"Digital Zone2": 1, 'My "Kids" Room': 4}

    isp.handle(*ZONE_LIST)

    isp.update_config.assert_not_called()
    driver.register_available_entities.assert_not_called()


def test_zone_list_entry_without_a_list_start_is_applied(isp: DeviceUnderTest) -> None:
    isp.handle(ZONE_LIST[1], "ssp.zones.end")

    assert isp.attributes.zones[1].name == "Digital Zone2"
    isp.update_config.assert_called_once_with(zones={"Digital Zone2": 1})


def test_zones_missing_from_the_list_are_dropped(isp: DeviceUnderTest) -> None:
    isp.handle(*ZONE_LIST)
    isp.attributes.zones[1].profiles = {"Downmix": 1}

    isp.handle("ssp.zones.start", ZONE_LIST[1], "ssp.zones.end")

    assert list(isp.attributes.zones) == [1]
    assert isp.attributes.zones[1].profiles == {"Downmix": 1}
    isp.update_config.assert_called_with(zones={"Digital Zone2": 1})


def test_zone_profiles_are_collected(isp: DeviceUnderTest) -> None:
    isp.handle(*ZONE_LIST)
    isp.attributes.zones[1].profiles = {"Old": 99}
    isp.push_update.reset_mock()

    isp.handle(
        "ssp.zones.profiles.start",
        'ssp.zones.profiles.list.[1, 1, "Downmix", 0, 0, 0, 0, 0]',
        'ssp.zones.profiles.list.[1, 7, "Late "Night"", 1, 0, 0, 0, 0]',
        'ssp.zones.profiles.list.[3, 241, "Default", 1, 0, 0, 0, 0]',
    )
    isp.push_update.assert_not_called()

    isp.handle("ssp.zones.profiles.end")
    isp.push_update.assert_called_once()

    zone2 = isp.attributes.zones[1]
    assert zone2.profile_list == ["Downmix", 'Late "Night"']
    assert zone2.profile == 'Late "Night"'
    assert isp.attributes.zones[4].profiles == {}
    assert 3 not in isp.attributes.zones


@pytest.mark.parametrize(
    ("message", "attribute", "expected"),
    [
        ("ssp.zones.volume.[1, -55]", "volume", 45),
        ("ssp.zones.volume.[1, -55.5]", "volume", 45),
        ("ssp.zones.mute.[1, 1]", "muted", True),
        ("ssp.zones.mute.[1, 0]", "muted", False),
        ("ssp.zones.eq.[1, 0]", "eq", False),
        ("ssp.zones.loudness.[1, 3]", "loudness_mode_id", 3),
        ("ssp.zones.bass.[1, 4]", "bass", 4),
        ("ssp.zones.treble.[1, -6]", "treble", -6),
        ("ssp.zones.useZone2.[1, 0]", "use_zone2_source", False),
        ("ssp.zones.profiles.[1, 7]", "profile_id", 7),
    ],
)
def test_zone_value_response(
    isp: DeviceUnderTest, message: str, attribute: str, expected: Any
) -> None:
    isp.handle(*ZONE_LIST)
    isp.push_update.reset_mock()

    isp.handle(message)

    assert getattr(isp.attributes.zones[1], attribute) == expected
    isp.push_update.assert_called_once()


def test_zone_value_response_for_an_unknown_zone_is_ignored(
    isp: DeviceUnderTest,
) -> None:
    isp.handle("ssp.zones.volume.[1, -55]")

    assert isp.attributes.zones == {}
    isp.push_update.assert_not_called()
