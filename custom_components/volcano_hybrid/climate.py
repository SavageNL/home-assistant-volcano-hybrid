"""Climate entity for Volcano Hybrid BLE device."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    FAN_OFF,
    FAN_ON,
    ClimateEntity,
    ClimateEntityDescription,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import VolcanoHybridConfigEntry, VolcanoHybridCoordinator
from .entity import VolcanoHybridEntity
from .volcano_ble import VolcanoSensor

PARALLEL_UPDATES = 0

# Home Assistant 2026.12 renamed the climate temperature attributes to native_*
# (native_temperature_unit, native_current_temperature, ...) and warns about the
# old names, which stop working in 2027.11. Older releases, back to the minimum
# this integration supports, only know the old names, so write whichever the
# running Home Assistant reads.
_ATTR_PREFIX = (
    "_attr_native_" if hasattr(ClimateEntity, "native_temperature_unit") else "_attr_"
)

SENSOR_DESCRIPTIONS: dict[str, ClimateEntityDescription] = {
    VolcanoSensor.VOLCANO: ClimateEntityDescription(
        key=VolcanoSensor.VOLCANO,
        name=None,
    ),
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: VolcanoHybridConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the climate entity for Volcano Hybrid."""
    coordinator = config_entry.runtime_data
    if VolcanoSensor.VOLCANO in coordinator.data.capabilities:
        async_add_entities([VolcanoHybridClimate(coordinator, VolcanoSensor.VOLCANO)])


class VolcanoHybridClimate(VolcanoHybridEntity, ClimateEntity):
    """Representation of a Volcano Hybrid climate."""

    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_target_temperature_step = 1

    def __init__(self, coordinator: VolcanoHybridCoordinator, key: str) -> None:
        """Initialize the climate."""
        super().__init__(coordinator, SENSOR_DESCRIPTIONS[key])
        setattr(self, _ATTR_PREFIX + "temperature_unit", UnitOfTemperature.CELSIUS)
        data = coordinator.data
        self._attr_min_temp = data.MIN_DISPLAY_TEMP
        self._attr_max_temp = data.MAX_TEMP
        features = (
            ClimateEntityFeature.TARGET_TEMPERATURE
            | ClimateEntityFeature.TURN_OFF
            | ClimateEntityFeature.TURN_ON
        )
        # Only the Volcano has a pump; the portable devices have no fan mode.
        self._has_fan = VolcanoSensor.PUMP_ACTIVE in data.capabilities
        if self._has_fan:
            features |= ClimateEntityFeature.FAN_MODE
            self._attr_fan_modes = [FAN_OFF, FAN_ON]
        self._attr_supported_features = features
        # Seed from the coordinator instead of inventing values: the entity
        # writes its first state before the first coordinator update, so made
        # up defaults end up in the recorder as if they were readings.
        self._update_attrs()

    def _update_attrs(self) -> None:
        """Reflect the coordinator data on the entity attributes."""
        data = self.coordinator.data
        setattr(self, _ATTR_PREFIX + "current_temperature", data.current_temp)
        setattr(self, _ATTR_PREFIX + "target_temperature", data.set_temp_state)
        self._attr_assumed_state = data.is_assumed

        # None means "not read from the device yet", which is reported as
        # unknown rather than claiming the device is off.
        heater_state = data.heater_state
        if heater_state is None:
            self._attr_hvac_mode = None
            self._attr_hvac_action = None
        elif heater_state:
            self._attr_hvac_mode = HVACMode.HEAT
            # Only the heating action is reported while the heater is on. With
            # no action set the card falls back to naming the mode, so holding
            # at temperature reads as "Heat" rather than "Idle".
            self._attr_hvac_action = HVACAction.HEATING if data.is_heating else None
        else:
            self._attr_hvac_mode = HVACMode.OFF
            # Switched off but still hot enough to keep its display lit, which
            # the device does not report and has to be inferred.
            self._attr_hvac_action = (
                HVACAction.IDLE if data.is_cooling else HVACAction.OFF
            )

        if self._has_fan:
            fan_state = data.get("fan_state")
            if fan_state is None:
                self._attr_fan_mode = None
            else:
                self._attr_fan_mode = FAN_ON if fan_state else FAN_OFF

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._update_attrs()
        super()._handle_coordinator_update()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature."""
        await self.coordinator.set_target_temperature(kwargs[ATTR_TEMPERATURE])

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set the HVAC mode."""
        await self.coordinator.set_heater(hvac_mode == HVACMode.HEAT)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set the fan mode."""
        await self.coordinator.set_fan(fan_mode == FAN_ON)
