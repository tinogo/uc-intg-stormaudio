"""
Select Entity.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from ucapi import EntityTypes, Select, StatusCodes
from ucapi.select import Attributes as SelectAttr
from ucapi.select import Commands as SelectCommands
from ucapi.select import States as SelectStates
from ucapi_framework import Entity, create_entity_id

from uc_intg_stormaudio.const import (
    StormAudioStates,
)
from uc_intg_stormaudio.device import StormAudioDevice

_LOG = logging.getLogger(__name__)


SelectOption = str | int


class SelectType(StrEnum):
    """Defines the supported select types for StormAudio devices."""

    AURO_PRESET = "auro_preset"
    AURO_STRENGTH = "auro_strength"
    DOLBY_MODE = "dolby_mode"
    IMAX_MODE = "imax_mode"
    LOUDNESS = "loudness"
    PRESET = "preset"
    SOUND_MODE = "sound_mode"
    STORM_XT = "storm_xt"


SELECT_STATE_MAPPING = {
    StormAudioStates.ON: SelectStates.ON,
    StormAudioStates.OFF: SelectStates.UNAVAILABLE,
    StormAudioStates.UNAVAILABLE: SelectStates.UNAVAILABLE,
    StormAudioStates.UNKNOWN: SelectStates.UNKNOWN,
}


class CommandMode(StrEnum):
    """Supported command execution strategies for select entities."""

    LIST_NAVIGATION = "list_navigation"
    DEVICE_NAVIGATION = "device_navigation"


@dataclass(frozen=True)
class SelectEntityConfig[OptionT: SelectOption]:
    """Defines all behavior required to build and handle a select entity."""

    name: str
    options_getter: Callable[[StormAudioDevice], Sequence[OptionT]]
    current_navigation_getter: Callable[[StormAudioDevice], OptionT | None]
    current_display_getter: Callable[[StormAudioDevice], SelectOption | None]
    setter: Callable[[StormAudioDevice, OptionT], Awaitable[Any]]
    option_parser: Callable[[Any], OptionT | None]
    command_mode: CommandMode = CommandMode.LIST_NAVIGATION
    next_command: Callable[[StormAudioDevice], Awaitable[Any]] | None = None
    previous_command: Callable[[StormAudioDevice], Awaitable[Any]] | None = None
    is_available: Callable[[StormAudioDevice], bool] | None = None


@dataclass(frozen=True)
class ResolvedSelectConfig:
    """Resolved config payload used for entity initialization."""

    identifier: str
    name: str
    entity_config: SelectEntityConfig[Any]


def _parse_string_option(option: Any) -> str | None:
    if isinstance(option, str):
        return option
    return None


def _parse_int_option(option: Any) -> int | None:
    if isinstance(option, bool):
        return None
    if isinstance(option, int):
        return option
    if isinstance(option, str):
        try:
            return int(option)
        except ValueError:
            return None
    return None


def _format_int_as_string(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


SELECT_ENTITY_CONFIG: dict[SelectType, SelectEntityConfig] = {
    SelectType.AURO_PRESET: SelectEntityConfig(
        name="Auro-Matic Preset",
        options_getter=lambda device: device.device_attributes.auro_preset_list,
        current_navigation_getter=lambda device: device.device_attributes.auro_preset,
        current_display_getter=lambda device: device.device_attributes.auro_preset,
        setter=lambda device, option: device.auro_preset_x(option),
        option_parser=_parse_string_option,
        is_available=lambda device: device.device_attributes.is_auro_upmixer_active,
    ),
    SelectType.AURO_STRENGTH: SelectEntityConfig(
        name="Auro-Matic Strength",
        options_getter=lambda device: device.device_attributes.auro_strength_list,
        current_navigation_getter=lambda device: device.device_attributes.auro_strength,
        current_display_getter=lambda device: _format_int_as_string(
            device.device_attributes.auro_strength
        ),
        setter=lambda device, option: device.auro_strength_x(option),
        option_parser=_parse_int_option,
        is_available=lambda device: device.device_attributes.is_auro_upmixer_active,
    ),
    SelectType.DOLBY_MODE: SelectEntityConfig(
        name="Dolby mode",
        options_getter=lambda device: device.device_attributes.dolby_mode_list,
        current_navigation_getter=lambda device: device.device_attributes.dolby_mode,
        current_display_getter=lambda device: device.device_attributes.dolby_mode,
        setter=lambda device, option: device.dolby_mode_x(option),
        option_parser=_parse_string_option,
        is_available=lambda device: device.device_attributes.is_dolby_upmixer_active,
    ),
    SelectType.IMAX_MODE: SelectEntityConfig(
        name="IMAX mode",
        options_getter=lambda device: device.device_attributes.imax_mode_list,
        current_navigation_getter=lambda device: device.device_attributes.imax_mode,
        current_display_getter=lambda device: device.device_attributes.imax_mode,
        setter=lambda device, option: device.imax_mode_x(option),
        option_parser=_parse_string_option,
        is_available=lambda device: device.device_attributes.is_imax_stream,
    ),
    SelectType.LOUDNESS: SelectEntityConfig(
        name="Loudness",
        options_getter=lambda device: device.device_attributes.loudness_list,
        current_navigation_getter=lambda device: device.device_attributes.loudness,
        current_display_getter=lambda device: device.device_attributes.loudness,
        setter=lambda device, option: device.loudness_x(option),
        option_parser=_parse_string_option,
    ),
    SelectType.PRESET: SelectEntityConfig(
        name="Preset",
        options_getter=lambda device: device.device_attributes.preset_list,
        current_navigation_getter=lambda device: device.device_attributes.preset,
        current_display_getter=lambda device: device.device_attributes.preset,
        setter=lambda device, option: device.preset_x(option),
        option_parser=_parse_string_option,
        command_mode=CommandMode.DEVICE_NAVIGATION,
        next_command=lambda device: device.preset_next(),
        previous_command=lambda device: device.preset_prev(),
    ),
    SelectType.SOUND_MODE: SelectEntityConfig(
        name="Sound mode",
        options_getter=lambda device: device.device_attributes.sound_mode_list,
        current_navigation_getter=lambda device: device.device_attributes.sound_mode,
        # Shows the preferred mode (ssp.surroundmode), even when the processor cannot
        # engage it; the Upmixer sensor reports the active mode (ssp.allowedmode).
        current_display_getter=lambda device: device.device_attributes.sound_mode,
        setter=lambda device, option: device.select_sound_mode(option),
        option_parser=_parse_string_option,
    ),
    SelectType.STORM_XT: SelectEntityConfig(
        name="StormXT",
        options_getter=lambda device: device.device_attributes.storm_xt_list,
        current_navigation_getter=lambda device: device.device_attributes.storm_xt,
        current_display_getter=lambda device: device.device_attributes.storm_xt,
        setter=lambda device, option: device.storm_xt_x(option),
        option_parser=_parse_string_option,
    ),
}


class StormAudioSelect(Select, Entity):
    """Select for the StormAudio ISPs."""

    def __init__(
        self,
        device: StormAudioDevice,
        select_type: SelectType,
    ) -> None:
        """Initialize the select entity."""
        self._device = device
        select_config = self._get_select_config(select_type, device)
        self._config: SelectEntityConfig[Any] = select_config.entity_config

        _LOG.debug("Initializing select: %s", select_config.identifier)

        super().__init__(
            identifier=select_config.identifier,
            name=select_config.name,
            attributes={},
            cmd_handler=self.handle_command,
        )

        self.subscribe_to_device(device)

    def _get_select_config(
        self, select_type: SelectType, device: StormAudioDevice
    ) -> ResolvedSelectConfig:
        """Get select configuration based on type."""
        config = SELECT_ENTITY_CONFIG.get(select_type)
        if config is None:
            raise ValueError(f"Unsupported select type: {select_type}")

        select_entity_id = create_entity_id(
            EntityTypes.SELECT,
            device.identifier,
            select_type,
        )

        return ResolvedSelectConfig(
            identifier=select_entity_id,
            name=f"{device.name} Select: {config.name}",
            entity_config=config,
        )

    async def handle_command(
        self,
        entity: Select,
        cmd_id: str,
        params: dict[str, Any] | None,
        _: Any | None = None,
    ) -> StatusCodes:
        """Handle select commands from the remote."""
        _LOG.debug(
            "[%s] Received command for select entity: %s %s",
            entity.id,
            cmd_id,
            params if params else "",
        )

        params = params or {}
        options = self._get_options()

        match cmd_id:
            case SelectCommands.SELECT_OPTION:
                await self._handle_select_option(options, params)
            case SelectCommands.SELECT_FIRST:
                if options:
                    await self._call_setter(options[0])
            case SelectCommands.SELECT_LAST:
                if options:
                    await self._call_setter(options[-1])
            case SelectCommands.SELECT_NEXT:
                await self._handle_select_next(options, params)
            case SelectCommands.SELECT_PREVIOUS:
                await self._handle_select_previous(options, params)
            case _:
                _LOG.warning("Unhandled command: %s", cmd_id)
                return StatusCodes.NOT_IMPLEMENTED

        return StatusCodes.OK

    def _is_available(self) -> bool:
        if self._config.is_available is None:
            return True
        return self._config.is_available(self._device)

    def _get_options(self) -> Sequence[SelectOption]:
        return self._config.options_getter(self._device)

    def _get_current_option_value(self) -> SelectOption | None:
        return self._config.current_display_getter(self._device)

    async def _call_setter(self, option: SelectOption) -> None:
        await self._config.setter(self._device, option)

    async def _handle_select_option(
        self, options: Sequence[SelectOption], params: dict[str, Any]
    ) -> None:
        # List navigation selects accept options only once their list is known.
        if self._config.command_mode == CommandMode.LIST_NAVIGATION and not options:
            return

        parsed_option = self._config.option_parser(params.get("option"))
        if parsed_option is not None:
            await self._call_setter(parsed_option)

    async def _handle_select_next(
        self, options: Sequence[SelectOption], params: dict[str, Any]
    ) -> None:
        if self._config.command_mode == CommandMode.DEVICE_NAVIGATION:
            if self._config.next_command is not None:
                await self._config.next_command(self._device)
            return

        current_option = self._config.current_navigation_getter(self._device)
        if current_option is None or current_option not in options:
            return

        current_index = options.index(current_option)
        if current_index < len(options) - 1:
            await self._call_setter(options[current_index + 1])
        elif params.get("cycle"):
            await self._call_setter(options[0])

    async def _handle_select_previous(
        self, options: Sequence[SelectOption], params: dict[str, Any]
    ) -> None:
        if self._config.command_mode == CommandMode.DEVICE_NAVIGATION:
            if self._config.previous_command is not None:
                await self._config.previous_command(self._device)
            return

        current_option = self._config.current_navigation_getter(self._device)
        if current_option is None or current_option not in options:
            return

        current_index = options.index(current_option)
        if current_index > 0:
            await self._call_setter(options[current_index - 1])
        elif params.get("cycle"):
            await self._call_setter(options[-1])

    def map_entity_states(self, device_state: StormAudioStates) -> SelectStates:
        """Convert a device-specific state to a UC API entity state."""
        return SELECT_STATE_MAPPING[device_state]

    async def sync_state(self) -> None:
        """Update the select attributes."""
        self.update(self._get_select_attributes())

    def _get_select_attributes(self) -> dict[str, Any]:
        """Build select attributes from configuration and current device state."""
        if not self._is_available():
            return {
                SelectAttr.STATE: SELECT_STATE_MAPPING[StormAudioStates.UNAVAILABLE],
                SelectAttr.CURRENT_OPTION: None,
                SelectAttr.OPTIONS: [],
            }

        current_option = self._get_current_option_value()
        options = self._get_options()

        return {
            SelectAttr.STATE: SELECT_STATE_MAPPING[self._device.state],
            SelectAttr.CURRENT_OPTION: current_option,
            SelectAttr.OPTIONS: options,
        }
