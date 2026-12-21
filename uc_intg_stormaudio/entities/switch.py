"""
Switch Entity.

:license: Mozilla Public License Version 2.0, see LICENSE for more details.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from ucapi import EntityTypes, StatusCodes, Switch
from ucapi.switch import Attributes as SwitchAttr
from ucapi.switch import Commands as SwitchCommands
from ucapi.switch import DeviceClasses, Options
from ucapi.switch import Features as SwitchFeatures
from ucapi.switch import States as SwitchStates
from ucapi_framework import Entity, create_entity_id

from uc_intg_stormaudio.const import StormAudioStates
from uc_intg_stormaudio.device import StormAudioDevice

_LOG = logging.getLogger(__name__)


class SwitchType(StrEnum):
    """Defines the supported switch types for StormAudio devices."""

    DOLBY_CENTER_SPREAD = "dolby_center_spread"
    DOLBY_VIRTUALIZER = "dolby_virtualizer"
    DTS_DIALOG_NORM = "dts_dialog_norm"
    STORM_XT = "storm_xt"


SWITCH_STATE_MAPPING = {
    StormAudioStates.ON: SwitchStates.ON,
    StormAudioStates.OFF: SwitchStates.UNAVAILABLE,
    StormAudioStates.UNAVAILABLE: SwitchStates.UNAVAILABLE,
    StormAudioStates.UNKNOWN: SwitchStates.UNKNOWN,
}


@dataclass(frozen=True)
class SwitchEntityConfig:
    """Defines all behavior required to build and handle a switch entity."""

    name: str
    value_getter: Callable[[StormAudioDevice], bool]
    on_command: Callable[[StormAudioDevice], Awaitable[None]]
    off_command: Callable[[StormAudioDevice], Awaitable[None]]
    toggle_command: Callable[[StormAudioDevice], Awaitable[None]]
    is_available: Callable[[StormAudioDevice], bool] | None = None


@dataclass(frozen=True)
class ResolvedSwitchConfig:
    """Resolved config payload used for switch initialization."""

    identifier: str
    name: str
    entity_config: SwitchEntityConfig


SWITCH_ENTITY_CONFIG: dict[SwitchType, SwitchEntityConfig] = {
    SwitchType.DOLBY_CENTER_SPREAD: SwitchEntityConfig(
        name="Dolby Center Spread",
        value_getter=lambda device: device.device_attributes.dolby_center_spread,
        on_command=lambda device: device.dolby_center_spread_on(),
        off_command=lambda device: device.dolby_center_spread_off(),
        toggle_command=lambda device: device.dolby_center_spread_toggle(),
        is_available=lambda device: device.device_attributes.is_dolby_upmixer_active,
    ),
    SwitchType.DOLBY_VIRTUALIZER: SwitchEntityConfig(
        name="Dolby Virtualizer",
        value_getter=lambda device: device.device_attributes.dolby_virtualizer,
        on_command=lambda device: device.dolby_virtualizer_on(),
        off_command=lambda device: device.dolby_virtualizer_off(),
        toggle_command=lambda device: device.dolby_virtualizer_toggle(),
        is_available=lambda device: device.device_attributes.is_dolby_upmixer_active,
    ),
    SwitchType.DTS_DIALOG_NORM: SwitchEntityConfig(
        name="DTS Dialog Normalization",
        value_getter=lambda device: device.device_attributes.dts_dialog_norm,
        on_command=lambda device: device.dts_dialog_norm_on(),
        off_command=lambda device: device.dts_dialog_norm_off(),
        toggle_command=lambda device: device.dts_dialog_norm_toggle(),
        is_available=lambda device: device.device_attributes.is_dts_or_imax_stream,
    ),
    SwitchType.STORM_XT: SwitchEntityConfig(
        name="StormXT",
        value_getter=lambda device: device.device_attributes.storm_xt_active,
        on_command=lambda device: device.storm_xt_on(),
        off_command=lambda device: device.storm_xt_off(),
        toggle_command=lambda device: device.storm_xt_toggle(),
    ),
}


class StormAudioSwitch(Switch, Entity):
    """Switch-Entity for the StormAudio ISPs."""

    def __init__(self, device: StormAudioDevice, switch_type: SwitchType) -> None:
        """Initialize the switch entity."""
        self._device = device

        switch_config = self._get_switch_config(switch_type, device)
        self._entity_config = switch_config.entity_config

        _LOG.debug("Initializing switch: %s", switch_config.identifier)

        super().__init__(
            identifier=switch_config.identifier,
            name=switch_config.name,
            features=[SwitchFeatures.ON_OFF, SwitchFeatures.TOGGLE],
            attributes={},
            device_class=DeviceClasses.SWITCH,
            options={Options.READABLE: True},
            cmd_handler=self.handle_command,
        )

        self.subscribe_to_device(device)

    def _get_switch_config(
        self, switch_type: SwitchType, device: StormAudioDevice
    ) -> ResolvedSwitchConfig:
        """Get switch configuration based on type."""
        config = SWITCH_ENTITY_CONFIG.get(switch_type)
        if config is None:
            raise ValueError(f"Unsupported switch type: {switch_type}")
        switch_entity_id = create_entity_id(
            EntityTypes.SWITCH,
            device.identifier,
            switch_type,
        )

        return ResolvedSwitchConfig(
            identifier=switch_entity_id,
            name=f"{device.name} Switch: {config.name}",
            entity_config=config,
        )

    async def handle_command(
        self,
        entity: Switch,
        cmd_id: str,
        params: dict[str, Any] | None,
        _: Any | None = None,
    ) -> StatusCodes:
        """Handle switch commands from the remote."""
        _LOG.debug(
            "[%s] Received command for switch entity: %s %s",
            entity.id,
            cmd_id,
            params if params else "",
        )

        match cmd_id:
            case SwitchCommands.ON:
                await self._entity_config.on_command(self._device)
            case SwitchCommands.OFF:
                await self._entity_config.off_command(self._device)
            case SwitchCommands.TOGGLE:
                await self._entity_config.toggle_command(self._device)
            case _:
                _LOG.warning("Unhandled command: %s", cmd_id)
                return StatusCodes.NOT_IMPLEMENTED

        return StatusCodes.OK

    def _is_available(self) -> bool:
        if self._entity_config.is_available is None:
            return True
        return self._entity_config.is_available(self._device)

    def map_entity_states(self, device_state: StormAudioStates) -> SwitchStates:
        """Convert a device-specific state to a UC API entity state."""
        return SWITCH_STATE_MAPPING[device_state]

    async def sync_state(self) -> None:
        """Update the switch attributes."""
        state = SWITCH_STATE_MAPPING[self._device.state]
        if state == SwitchStates.ON:
            if not self._is_available():
                state = SwitchStates.UNAVAILABLE
            elif not self._entity_config.value_getter(self._device):
                state = SwitchStates.OFF
        self.update({SwitchAttr.STATE: state})
