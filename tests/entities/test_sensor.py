"""Tests for the sensor entities."""

from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from ucapi.sensor import Attributes as SensorAttr
from ucapi.sensor import DeviceClasses, Options
from ucapi.sensor import States as SensorStates

from tests.helpers import DeviceUnderTest
from uc_intg_stormaudio.const import StormAudioStates, UpmixerMode
from uc_intg_stormaudio.device_attributes import HdmiOutput
from uc_intg_stormaudio.entities.sensor import SensorType, StormAudioSensor

DB_OPTIONS = {Options.CUSTOM_UNIT: "dB", Options.DECIMALS: 1}

# Sensor type -> (name, device class, options)
SENSOR_SETUP = {
    SensorType.AUDIO_STREAM: ("Audio Stream", DeviceClasses.CUSTOM, {}),
    SensorType.AURO_PRESET: ("Auro-Matic Preset", DeviceClasses.CUSTOM, {}),
    SensorType.AURO_STRENGTH: ("Auro-Matic Strength", DeviceClasses.CUSTOM, {}),
    SensorType.BASS_DB: ("Bass", DeviceClasses.CUSTOM, DB_OPTIONS),
    SensorType.BRIGHTNESS_DB: ("Brightness", DeviceClasses.CUSTOM, DB_OPTIONS),
    SensorType.CENTER_ENHANCE_DB: (
        "Center enhance",
        DeviceClasses.CUSTOM,
        DB_OPTIONS,
    ),
    SensorType.DOLBY_MODE: ("Dolby mode", DeviceClasses.CUSTOM, {}),
    SensorType.DOLBY_CENTER_SPREAD: (
        "Dolby Center Spread",
        DeviceClasses.BINARY,
        {},
    ),
    SensorType.DOLBY_VIRTUALIZER: ("Dolby Virtualizer", DeviceClasses.BINARY, {}),
    SensorType.HDMI_1_VIDEO_STREAM: (
        "HDMI-Out 1 Video Stream",
        DeviceClasses.CUSTOM,
        {},
    ),
    SensorType.HDMI_2_VIDEO_STREAM: (
        "HDMI-Out 2 Video Stream",
        DeviceClasses.CUSTOM,
        {},
    ),
    SensorType.LFE_ENHANCE_DB: ("LFE enhance", DeviceClasses.CUSTOM, DB_OPTIONS),
    SensorType.LOUDNESS: ("Loudness", DeviceClasses.CUSTOM, DB_OPTIONS),
    SensorType.MUTE: ("Mute", DeviceClasses.BINARY, {}),
    SensorType.PRESET: ("Preset", DeviceClasses.CUSTOM, {}),
    SensorType.SOURCE: ("Source", DeviceClasses.CUSTOM, {}),
    SensorType.STORM_XT: ("StormXT", DeviceClasses.BINARY, {}),
    SensorType.SURROUND_ENHANCE_DB: (
        "Surround enhance",
        DeviceClasses.CUSTOM,
        DB_OPTIONS,
    ),
    SensorType.TREBLE_DB: ("Treble", DeviceClasses.CUSTOM, DB_OPTIONS),
    SensorType.UPMIXER_MODE: ("Upmixer", DeviceClasses.CUSTOM, {}),
    SensorType.VOLUME_DB: ("Volume", DeviceClasses.CUSTOM, DB_OPTIONS),
}

HDMI_STREAM = HdmiOutput(
    input_name="Apple TV",
    timing="4K60",
    copy_protection="HDCP 2.3",
    color_space="YCbCr 4:2:2",
    color_depth="12 bits",
    mode="HDMI",
    hdr="HDR10",
)
HDMI_STREAM_VALUE = "4K60, HDCP 2.3, YCbCr 4:2:2, 12 bits, HDMI, HDR10"


def get_attributes(isp: DeviceUnderTest, sensor_type: SensorType) -> dict[str, Any]:
    """Return the attributes the sensor reports for the current device state."""
    sensor = StormAudioSensor(isp.device, sensor_type)
    update = MagicMock()
    sensor.update = update
    isp.loop.run_until_complete(sensor.sync_state())
    update.assert_called_once()
    return update.call_args.args[0]


def test_every_sensor_type_is_tested() -> None:
    assert set(SENSOR_SETUP) == set(SensorType)


@pytest.mark.parametrize("sensor_type", list(SensorType))
def test_sensor_is_set_up_from_the_type(
    isp: DeviceUnderTest, sensor_type: SensorType
) -> None:
    name, device_class, options = SENSOR_SETUP[sensor_type]
    sensor = StormAudioSensor(isp.device, sensor_type)

    assert sensor.id == f"sensor.isp.{sensor_type}"
    assert sensor.name == {"en": f"ISP Sensor: {name}"}
    assert sensor.features == []
    assert sensor.device_class == device_class
    assert sensor.options == options
    assert sensor.attributes == {}


def test_unsupported_sensor_type_is_rejected(isp: DeviceUnderTest) -> None:
    with pytest.raises(ValueError, match="Unsupported sensor type: unknown"):
        StormAudioSensor(isp.device, cast(SensorType, "unknown"))


@pytest.mark.parametrize(
    ("sensor_type", "device_attributes", "expected_value", "expected_unit"),
    [
        (
            SensorType.AUDIO_STREAM,
            {
                "audio_stream": "Dolby Atmos",
                "audio_format": "7.1.4",
                "audio_sample_rate": "48 kHz",
            },
            "Dolby Atmos, 7.1.4, 48 kHz",
            None,
        ),
        (
            SensorType.AUDIO_STREAM,
            {"audio_stream": "PCM", "audio_format": "", "audio_sample_rate": "48 kHz"},
            "PCM, 48 kHz",
            None,
        ),
        (
            SensorType.AUDIO_STREAM,
            {"audio_stream": "None", "audio_format": "2.0"},
            "-",
            None,
        ),
        (
            SensorType.AURO_PRESET,
            {"actual_upmixer_mode_id": UpmixerMode.AURO_MATIC, "auro_preset_id": 1},
            "Medium",
            None,
        ),
        (
            SensorType.AURO_STRENGTH,
            {"actual_upmixer_mode_id": UpmixerMode.AURO_MATIC, "auro_strength": 7},
            "7",
            None,
        ),
        (SensorType.BASS_DB, {"bass": -2}, "-2", "dB"),
        (SensorType.BRIGHTNESS_DB, {"brightness": 3}, "3", "dB"),
        (SensorType.CENTER_ENHANCE_DB, {"center_enhance": 1}, "1", "dB"),
        (
            SensorType.DOLBY_MODE,
            {"actual_upmixer_mode_id": UpmixerMode.DOLBY_SURROUND, "dolby_mode_id": 2},
            "Music",
            None,
        ),
        (
            SensorType.DOLBY_CENTER_SPREAD,
            {
                "actual_upmixer_mode_id": UpmixerMode.DOLBY_SURROUND,
                "dolby_center_spread": True,
            },
            "on",
            "sound",
        ),
        (
            SensorType.DOLBY_CENTER_SPREAD,
            {
                "actual_upmixer_mode_id": UpmixerMode.DOLBY_SURROUND,
                "dolby_center_spread": False,
            },
            "off",
            "sound",
        ),
        (
            SensorType.DOLBY_VIRTUALIZER,
            {
                "actual_upmixer_mode_id": UpmixerMode.DOLBY_SURROUND,
                "dolby_virtualizer": True,
            },
            "on",
            "sound",
        ),
        (
            SensorType.HDMI_1_VIDEO_STREAM,
            {"hdmi_1": HDMI_STREAM},
            HDMI_STREAM_VALUE,
            None,
        ),
        (
            SensorType.HDMI_1_VIDEO_STREAM,
            {"hdmi_1": HdmiOutput(input_name="-", timing="4K60")},
            "-",
            None,
        ),
        (
            SensorType.HDMI_2_VIDEO_STREAM,
            {"hdmi_2": HDMI_STREAM},
            HDMI_STREAM_VALUE,
            None,
        ),
        (
            SensorType.HDMI_2_VIDEO_STREAM,
            {"hdmi_1": HDMI_STREAM, "hdmi_2": HdmiOutput(timing="4K60")},
            "-",
            None,
        ),
        (SensorType.LFE_ENHANCE_DB, {"lfe_enhance": -4}, "-4", "dB"),
        (SensorType.LOUDNESS, {"loudness_mode_id": 1}, "Low", None),
        (SensorType.MUTE, {"muted": True}, "on", "sound"),
        (SensorType.MUTE, {"muted": False}, "off", "sound"),
        (SensorType.PRESET, {"presets": {"Movie": 1}, "preset_id": 1}, "Movie", None),
        (SensorType.SOURCE, {"sources": {"TV": 4}, "source_id": 4}, "TV", None),
        (SensorType.STORM_XT, {"storm_xt_active": True}, "on", "sound"),
        (SensorType.SURROUND_ENHANCE_DB, {"surround_enhance": 5}, "5", "dB"),
        (SensorType.TREBLE_DB, {"treble": -6}, "-6", "dB"),
        (
            SensorType.UPMIXER_MODE,
            {"actual_upmixer_mode_id": UpmixerMode.DTS_NEURAL_X},
            "DTS Neural:X",
            None,
        ),
        (SensorType.VOLUME_DB, {"volume": 60}, "-40", "dB"),
    ],
)
def test_sensor_reports_the_device_value(
    isp: DeviceUnderTest,
    sensor_type: SensorType,
    device_attributes: dict[str, Any],
    expected_value: str,
    expected_unit: str | None,
) -> None:
    isp.attributes.state = StormAudioStates.ON
    for name, value in device_attributes.items():
        setattr(isp.attributes, name, value)

    expected = {SensorAttr.STATE: SensorStates.ON, SensorAttr.VALUE: expected_value}
    if expected_unit is not None:
        expected[SensorAttr.UNIT] = expected_unit
    assert get_attributes(isp, sensor_type) == expected


@pytest.mark.parametrize(
    ("sensor_type", "device_attributes"),
    [
        (SensorType.AURO_PRESET, {"auro_preset_id": 1}),
        (SensorType.AURO_STRENGTH, {"auro_strength": 7}),
        (SensorType.DOLBY_CENTER_SPREAD, {"dolby_center_spread": True}),
        (SensorType.DOLBY_MODE, {"dolby_mode_id": 2}),
        (SensorType.DOLBY_VIRTUALIZER, {"dolby_virtualizer": True}),
    ],
)
def test_upmixer_sensor_is_unavailable_for_other_upmixers(
    isp: DeviceUnderTest,
    sensor_type: SensorType,
    device_attributes: dict[str, Any],
) -> None:
    isp.attributes.state = StormAudioStates.ON
    isp.attributes.actual_upmixer_mode_id = UpmixerMode.NATIVE
    for name, value in device_attributes.items():
        setattr(isp.attributes, name, value)

    assert get_attributes(isp, sensor_type) == {
        SensorAttr.STATE: SensorStates.UNAVAILABLE,
        SensorAttr.VALUE: None,
    }


@pytest.mark.parametrize(
    ("device_state", "expected_state"),
    [
        (StormAudioStates.ON, SensorStates.ON),
        (StormAudioStates.OFF, SensorStates.UNAVAILABLE),
        (StormAudioStates.UNAVAILABLE, SensorStates.UNAVAILABLE),
        (StormAudioStates.UNKNOWN, SensorStates.UNKNOWN),
    ],
)
def test_sensor_state_follows_the_device_state(
    isp: DeviceUnderTest,
    device_state: StormAudioStates,
    expected_state: SensorStates,
) -> None:
    isp.attributes.state = device_state
    isp.attributes.muted = True
    sensor = StormAudioSensor(isp.device, SensorType.MUTE)

    assert sensor.map_entity_states(device_state) == expected_state
    assert get_attributes(isp, SensorType.MUTE) == {
        SensorAttr.STATE: expected_state,
        SensorAttr.VALUE: "on",
        SensorAttr.UNIT: "sound",
    }
