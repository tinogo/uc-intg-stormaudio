# Unfolded Circle Integration StormAudio

This repository contains the source code for the [Unfolded Circle Remote Two/3](https://www.unfoldedcircle.com/) integration driver for StormAudio devices. The Focal Astral 16 and Bryston SP4 should work, too.

The integration is based on the amazing work of JackJPowell's [ucapi-framework](https://github.com/jackjpowell/ucapi-framework).

## Table of contents

1. [Supported entity types](#supported-entity-types)
2. [Installation instructions](#installation-instructions)
3. [Update instructions](#update-instructions)
4. [Versioning](#versioning)
5. [Changelog](#changelog)
6. [Development](#development)
7. [Resources](#resources)
8. [License](#license)

## Supported entity types

- [Media player](#media-player-entity)
- [Remote](#remote-entity)
- [Numbers](#number-entity)
- [Selects](#select-entity)
- [Sensors](#sensor-entity)
- [Switches](#switch-entity)
- [Zone media players](#zone-media-player-entity)

### Media Player entity

The Media Player entity implements the following features:
- `ON_OFF`: Provides dedicated on/off commands
- `DPAD`: Enables navigating your ISPs front panel (for supported models)
- `TOGGLE`: Provides the power toggle
- `VOLUME`: Enables adjusting the volume slider via the Remote 3's touch slider
- `VOLUME_UP_DOWN`: Provides dedicated volume up/down commands
- `HOME`: Provides the home and back commands. Both commands are mapped to the `back` command, as there is no `home` command for the ISPs
- `MUTE`: Mutes the device
- `UNMUTE`: Unmutes the device
- `MUTE_TOGGLE`: Toggles the mute state of the device
- `SELECT_SOUND_MODE`: Provides a dropdown of available sound modes (Upmixers)
- `SELECT_SOURCE`: Provides a dropdown of available sources

The entity doesn't provide any of the playback features, though, as the StormAudio API doesn't provide any of those commands (they would only be active for Roon anyway).

Furthermore, the Media Player entity implements all the Simple-Commands provided by the Remote entity, too.

### Remote entity

The Media Player entity implements the following features:
- `ON_OFF`: Provides dedicated on/off commands
- `TOGGLE`: Provides the power toggle
- `SEND_CMD`: Allows sending a (custom) command to the device
- `SEND_CMD_SEQUENCE`: Allows sending a (custom) command sequence to the device

Furthermore, it implements many Simple-Commands.

The commands `SEND_CMD` and `SEND_CMD_SEQUENCE` allow the user to send any of your StormAudio's supported TCP commands (see https://www.stormaudio.com/tools-guides/ → Drivers Packages → TCP/IP API for reference).

Additionally, you can send the following custom commands for the `send_cmd` and `send_cmd_sequence` commands:
1. `PRESET_<YourPresetName>` --> This will select the given preset on your device.
2. `SOURCE_<YourSourceName>` --> This will select the given source on your device.
3. `VOLUME_<YourVolumeLevel>` --> This will set the volume level on your device to the given value (i.e. `VOLUME_45` will result in `-55dB` in your ISP).

### Number entity

This integration provides the following Number-Entities:
- Auro-Matic strength (only available while the Auro-Matic upmixer is active)
- Tone controls (Bass, Treble, Brightness, Center enhancement, Surround enhancement, LFE enhancement)

### Select entity

This integration provides the following Select-Types:
- Auro-Matic presets
- Auro-Matic strength
- Dolby mode
- IMAX mode
- Loudness
- Presets
- Sound mode (aka Upmixers)
- StormXT

### Sensor entity

This integration provides the following sensors:
- Current Volume
- Muted Status
- Current Audio-Stream-Info (Stream (like PCM, DTS, etc.), input channel configuration and Samplerate)
- Current Auro-Matic Preset
- Current Auro-Matic Strength
- Current Dolby Mode
- Current Dolby Center Spread Setting
- Current Dolby Virtualizer Setting
- Current Loudness Setting
- Current Preset
- Current Source
- Current Upmixer
- StormXT Status
- Tone controls (Bass, Treble, Brightness, Center enhancement, Surround enhancement, LFE enhancement)

### Switch entity

This integration provides the following Switch-Entities:
- Dolby Center Spread (only available while the Dolby Surround upmixer is active)
- Dolby Virtualizer
- DTS Dialog Normalization (only available while a DTS or IMAX stream is playing)
- StormXT

### Zone media player entity

The integration creates an additional Media Player entity for every zone configured in your ISP (e.g. Zone2 or headphone zones). The zones are read from the ISP as soon as the integration connects to it (even while the ISP is in standby) and are remembered, so their entities stay available while the ISP is unreachable. Controlling a zone requires the ISP to be powered on. Entities for newly configured zones are added automatically; restart the integration to remove the entities of deleted zones.

The zone Media Player entities implement the following features:
- `VOLUME`: Enables adjusting the zone's volume slider via the Remote 3's touch slider
- `VOLUME_UP_DOWN`: Provides dedicated volume up/down commands for the zone
- `MUTE`, `UNMUTE`, `MUTE_TOGGLE`: Mutes/unmutes the zone
- `SELECT_SOUND_MODE`: Provides a dropdown of the zone's audio profiles

The zone state follows the power state of the ISP. Furthermore, the following Simple-Commands are available for each zone:
- `VOLUME_UP`, `VOLUME_DOWN`, `MUTE_ON`, `MUTE_OFF`, `MUTE_TOGGLE`
- `EQ_ON`, `EQ_OFF`, `EQ_TOGGLE`
- `LOUDNESS_OFF`, `LOUDNESS_LOW`, `LOUDNESS_MEDIUM`, `LOUDNESS_FULL`
- `BASS_UP`, `BASS_DOWN`, `BASS_RESET`, `TREBLE_UP`, `TREBLE_DOWN`, `TREBLE_RESET`
- `ZONE2_SOURCE_ON`, `ZONE2_SOURCE_OFF`, `ZONE2_SOURCE_TOGGLE`: Plays the Zone2 source instead of the main source in the zone

## Installation instructions

1. Download the integration package (tar.gz file) from the [Releases](https://github.com/tinogo/uc-intg-stormaudio/releases) page
2. Upload the archive via the Remote's web configurator: "Integrations" → "Install custom"
3. Configure your device through the setup wizard

## Update instructions

1. Download the integration package (tar.gz file) from the [Releases](https://github.com/tinogo/uc-intg-stormaudio/releases) page
2. Remove the existing integration from the Remote (twice) → no worries, all your configured activity settings will still be there.
3. Upload the archive via the Remote's web configurator: "Integrations" → "Install custom"
4. Configure your device through the setup wizard

## Versioning

We use [SemVer](https://semver.org) for versioning. For the versions available, see the [tags and releases in this repository](https://github.com/tinogo/uc-intg-stormaudio/releases).

## Changelog

The major changes found in each new release are listed in the [changelog](https://github.com/tinogo/uc-intg-stormaudio/blob/main/CHANGELOG.md) and under the GitHub [releases](https://github.com/tinogo/uc-intg-stormaudio/releases).

## Development

### Project Structure

```
├── driver.json              # Integration metadata and configuration
├── uc_intg_stormaudio/      # Main integration code
│   ├── __init__.py          # Main entry point
│   ├── config.py            # device configuration dataclass
│   ├── const.py             # Constants
│   ├── device.py            # Device communication and state management
│   ├── device_attributes.py # Contains the device attributes, i.e. the state of the StormAudio ISP
│   ├── discover.py          # Network device discovery
│   ├── helpers.py           # Common used helper files
│   ├── entities/            # Unfolded Circle entities
│   │   ├── media_player.py  # Media player entity
│   │   ├── number.py        # Number entity
│   │   ├── remote.py        # Remote entity
│   │   ├── select_entity.py # Select entity
│   │   ├── sensor.py        # Sensor entity
│   │   ├── switch.py        # Switch entity
│   │   └── zone_media_player.py # Media player entity of a zone
│   ├── setup.py             # Setup flow and user configuration
│   ├── stormaudio.py        # The basic TCP-/Telnet-client for communicating with StormAudio devices
│   └── zone.py              # Commands of a single zone of the StormAudio ISP
├── config/                  # Runtime configuration storage
├── Dockerfile               # Container image and driver build configuration
├── pyproject.toml           # Project and dependency configuration
└── uv.lock                  # Locked dependency versions
```

### Prerequisites

- Python 3.14+
- uv
- Docker, Docker Compose

### Running the integration

1. Prepare the environment:
   ```bash
   uv venv
   ```

2. Install dependencies:
   ```bash
   uv sync --locked
   ```

3. Install the git-hooks:
   ```bash
   uv run pre-commit install
   ```

4. Run the integration either locally or via a Compose environment:
   1. Locally:
      ```bash
      uv run python3 uc_intg_stormaudio
      ```
   2. via Compose:
      ```bash
      docker compose up --remove-orphans --build --watch --pull=always
      ```

### Building the driver

The driver bundle is built with PyInstaller inside the `driver` stage of the `Dockerfile`, the same way as in CI:

```bash
docker build --platform linux/arm64 --target driver --output dist .
```

The bundle is written to `dist/intg-<driver_id>/`. Building for `linux/arm64` on an x86 host requires QEMU emulation.

### Adding and removing dependencies

#### Adding dependencies

```bash
uv add <dependency>
```

#### Removing dependencies

```bash
uv remove <dependency>
```

#### Updating a single dependency

```bash
uv lock --upgrade-package <dependency>
```

#### Updating all dependencies

```bash
uv lock --upgrade
```

### Environment Variables

| Variable                   | Description                                 | Default   |
|----------------------------|---------------------------------------------|-----------|
| `UC_LOG_LEVEL`             | Logging level (DEBUG, INFO, WARNING, ERROR) | `DEBUG`   |
| `UC_CONFIG_HOME`           | Configuration directory path                | `/config` |
| `UC_INTEGRATION_INTERFACE` | Network interface to bind                   | `0.0.0.0` |
| `UC_INTEGRATION_HTTP_PORT` | HTTP port for the integration               | `9090`    |
| `UC_DISABLE_MDNS_PUBLISH`  | Disable mDNS advertisement                  | `false`   |


## Resources

- [UC Integration Python Library](https://github.com/aitatoi/integration-python-library)
- [UCAPI Framework](https://github.com/jackjpowell/ucapi-framework)
- [Unfolded Circle Developer Documentation](https://github.com/unfoldedcircle/core-api)

## License

Mozilla Public License Version 2.0 – see [LICENSE](LICENSE) for details.
