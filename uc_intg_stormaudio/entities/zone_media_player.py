"""
Zone Media Player Entity.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import logging
from collections.abc import Callable
from typing import Any

from ucapi import EntityTypes, MediaPlayer, StatusCodes, media_player
from ucapi.media_player import Attributes as MediaAttr
from ucapi.media_player import DeviceClasses
from ucapi.media_player import States as MediaPlayerStates
from ucapi_framework import Entity, create_entity_id

from uc_intg_stormaudio.config import StormAudioConfig
from uc_intg_stormaudio.const import StormAudioStates, ZoneSimpleCommands
from uc_intg_stormaudio.device import StormAudioDevice
from uc_intg_stormaudio.zone import StormAudioZone

_LOG = logging.getLogger(__name__)

ZONE_STATE_MAPPING = {
    StormAudioStates.ON: MediaPlayerStates.ON,
    StormAudioStates.OFF: MediaPlayerStates.OFF,
    StormAudioStates.UNAVAILABLE: MediaPlayerStates.UNAVAILABLE,
    StormAudioStates.UNKNOWN: MediaPlayerStates.UNKNOWN,
}


class StormAudioZoneMediaPlayer(MediaPlayer, Entity):
    """Media Player entity for a zone (e.g. Zone2 or a headphone zone) of the processor."""

    def __init__(
        self,
        device_config: StormAudioConfig,
        device: StormAudioDevice,
        zone_name: str,
        zone_id: int,
    ) -> None:
        """
        Initialize the zone media player entity.

        :param device_config: Device configuration from the setup
        :param device: The device instance to control
        :param zone_name: The name of the zone configured in the processor
        :param zone_id: The ID of the zone in the processor
        """
        self._zone = StormAudioZone(device, zone_id)

        self._command_map: dict[str, Callable] = {
            media_player.Commands.VOLUME_UP.value: self._zone.volume_up,
            media_player.Commands.VOLUME_DOWN.value: self._zone.volume_down,
            media_player.Commands.MUTE.value: self._zone.mute_on,
            media_player.Commands.UNMUTE.value: self._zone.mute_off,
            media_player.Commands.MUTE_TOGGLE.value: self._zone.mute_toggle,
            **self._zone.simple_command_map(),
        }

        entity_id = create_entity_id(
            EntityTypes.MEDIA_PLAYER, device.identifier, f"zone_{zone_id}"
        )

        _LOG.debug("Initializing zone media player entity: %s", entity_id)

        super().__init__(
            identifier=entity_id,
            name=f"{device_config.name} {zone_name}",
            features=[
                media_player.Features.VOLUME,
                media_player.Features.VOLUME_UP_DOWN,
                media_player.Features.MUTE,
                media_player.Features.UNMUTE,
                media_player.Features.MUTE_TOGGLE,
                media_player.Features.SELECT_SOUND_MODE,
            ],
            attributes={},
            device_class=DeviceClasses.RECEIVER,
            options={
                media_player.Options.SIMPLE_COMMANDS: [
                    member.value for member in ZoneSimpleCommands
                ]
            },
            cmd_handler=self.handle_command,
        )

        self.subscribe_to_device(device)

    async def handle_command(
        self,
        entity: MediaPlayer,
        cmd_id: str,
        params: dict[str, Any] | None,
        _: Any | None = None,
    ) -> StatusCodes:
        """
        Handle zone media player commands from the remote.

        :param entity: The media player entity receiving the command
        :param cmd_id: The command identifier
        :param params: Optional command parameters
        :param _: Optional parameter containing the websocket resource

        :return: Status code indicating success or failure
        """
        _LOG.info(
            "[%s] Received command: %s %s", entity.id, cmd_id, params if params else ""
        )

        try:
            match cmd_id:
                case cmd_id if cmd_id in self._command_map:
                    await self._command_map[cmd_id]()

                case media_player.Commands.VOLUME:
                    volume = params.get("volume") if params else None
                    if volume is None:
                        return StatusCodes.BAD_REQUEST
                    await self._zone.volume_x(volume)

                case media_player.Commands.SELECT_SOUND_MODE:
                    mode = params.get("mode") if params else None
                    if not mode:
                        return StatusCodes.BAD_REQUEST
                    await self._zone.profile_x(mode)

                case _:
                    _LOG.warning("Unhandled command: %s", cmd_id)
                    return StatusCodes.NOT_IMPLEMENTED

            return StatusCodes.OK

        except ValueError as ex:
            _LOG.warning("Invalid parameters for command %s: %s", cmd_id, ex)
            return StatusCodes.BAD_REQUEST

        except Exception:
            _LOG.exception("Error executing command %s", cmd_id)
            return StatusCodes.SERVER_ERROR

    def map_entity_states(self, device_state: StormAudioStates) -> MediaPlayerStates:
        """Convert a device-specific state to a UC API entity state."""
        return ZONE_STATE_MAPPING[device_state]

    async def sync_state(self) -> None:
        """Update the zone media player attributes."""
        update: dict[str, Any] = {MediaAttr.STATE: ZONE_STATE_MAPPING[self._zone.state]}

        if zone := self._zone.attributes:
            update |= {
                MediaAttr.VOLUME: zone.volume,
                MediaAttr.MUTED: zone.muted,
                MediaAttr.SOUND_MODE: zone.profile,
                MediaAttr.SOUND_MODE_LIST: zone.profile_list,
            }

        self.update(update)
