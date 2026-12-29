"""State of a Venty or Veazy, filled from the frames in qvap_frames."""

from __future__ import annotations

import re
import time
from collections import deque
from datetime import UTC, datetime
from typing import ClassVar

from .auto_off import AutoOffClock
from .const import (
    PORTABLE_MAX_READING,
    PORTABLE_MAX_TEMP,
    PORTABLE_MIN_DISPLAY_TEMP,
    PORTABLE_MIN_TEMP,
    DeviceFamily,
    VolcanoSensor,
)
from .data import DeviceData, VolcanoHybridDataStatusProvider
from .qvap_frames import (
    BIT2_PERMANENT_BLUETOOTH,
    BIT_BOOST_VISUALIZATION,
    BIT_CHARGE_LIMIT,
    BIT_CHARGE_OPTIMIZATION,
    BIT_FAHRENHEIT,
    BIT_SETPOINT_REACHED,
    BIT_TARGET_CHANGED,
    CMD_ADVERTISING,
    CMD_FIRMWARE,
    CMD_SETTINGS,
    CMD_STATUS,
    CMD_USAGE,
    HEATER_MODE_BOOST,
    HEATER_MODE_OFF,
    HEATER_MODE_SUPERBOOST,
    QvapFirmware,
    QvapIdentity,
    QvapSettings,
    QvapStatus,
    QvapUsage,
)

HEATER_MODE_OPTIONS = ["off", "heating", "boost", "superboost"]
# Spec §3.3: 2 blue, 3 pink, 4 orange, anything else black.
COLOR_OPTIONS = ["black", "blue", "pink", "orange"]
_COLOR_BY_INDEX = {2: "blue", 3: "pink", 4: "orange"}
# The vendor app reads major/minor out of `V01.13` with `(\d+)\.?(\d+)$`.
_FIRMWARE = re.compile(r"(\d+)\.?(\d+)$")

# Raw frames kept for the diagnostics download. Never CMD_IDENTITY: it holds the
# serial, and in the device's special mode a chip UID (spec §3.3).
_RECORDED_COMMANDS = frozenset(
    {CMD_STATUS, CMD_FIRMWARE, CMD_USAGE, CMD_SETTINGS, CMD_ADVERTISING}
)
# Only changed status frames are kept, so at one poll a second this is at least
# five minutes: enough for a heat-up and a few target changes.
STATUS_HISTORY_LENGTH = 300

_SHARED_CAPABILITIES = frozenset(
    {
        VolcanoSensor.VOLCANO,
        VolcanoSensor.FIRMWARE,
        VolcanoSensor.BOOST_TEMP,
        VolcanoSensor.SUPERBOOST_TEMP,
        VolcanoSensor.BRIGHTNESS,
        VolcanoSensor.SHOWING_CELSIUS,
        VolcanoSensor.VIBRATION,
        VolcanoSensor.CHARGE_OPTIMIZATION,
        VolcanoSensor.CHARGE_LIMIT,
        VolcanoSensor.BOOST_VISUALIZATION,
        VolcanoSensor.BOOST_TIMEOUT_DISABLED,
        VolcanoSensor.AUTO_CONNECT,
        VolcanoSensor.BATTERY,
        VolcanoSensor.AUTO_OFF_COUNTDOWN,
        VolcanoSensor.AUTO_OFF_AT,
        VolcanoSensor.HEATER_MODE,
        VolcanoSensor.HEAT_TIME,
        VolcanoSensor.CHARGING_TIME,
        VolcanoSensor.RSSI,
        VolcanoSensor.CONNECTED_ADDR,
        VolcanoSensor.AT_TEMPERATURE,
        VolcanoSensor.HEATER_ACTIVE,
        VolcanoSensor.CHARGING,
        VolcanoSensor.BOOST_MODE,
        VolcanoSensor.SUPERBOOST_MODE,
        VolcanoSensor.TARGET_CHANGED_ON_DEVICE,
        VolcanoSensor.BOOTLOADER_MODE,
        VolcanoSensor.CONNECTED,
        VolcanoSensor.RECONNECT,
        VolcanoSensor.DELAYED_RECONNECT,
        VolcanoSensor.FIND_DEVICE,
        VolcanoSensor.PERMANENT_BLUETOOTH,
    }
)


def parse_qvap_firmware(version: str | None) -> tuple[int, int] | None:
    """Major/minor out of the `V01.13`-style string of a command-0x02 reply."""
    if version is None or (match := _FIRMWARE.search(version)) is None:
        return None
    return (int(match.group(1)), int(match.group(2)))


class QvapData(DeviceData):
    """Data object for the Venty/Veazy protocol family."""

    MIN_TEMP = PORTABLE_MIN_TEMP
    MAX_TEMP = PORTABLE_MAX_TEMP
    MAX_READING = PORTABLE_MAX_READING
    MIN_DISPLAY_TEMP = PORTABLE_MIN_DISPLAY_TEMP
    # The Veazy reports the visualisation bit inverted (spec §2.3).
    INVERT_BOOST_VISUALIZATION: ClassVar[bool] = False
    # The first firmware the vendor app offers permanent Bluetooth and "Locate
    # device" on (spec §5); None when every firmware has them.
    BLUETOOTH_FEATURES_FIRMWARE: ClassVar[tuple[int, int] | None] = None

    def __init__(self, device: VolcanoHybridDataStatusProvider) -> None:
        """Initialize the Qvap fields."""
        super().__init__(device)
        self.battery: int | None = None
        self.charging: bool | None = None
        self.boost_temp: int | None = None
        self.superboost_temp: int | None = None
        self.heater_mode: int | None = None
        self.auto_off_countdown: int | None = None
        self._auto_off = AutoOffClock()
        self.showing_celsius: bool | None = None
        self.charge_optimization: bool | None = None
        self.charge_limit: bool | None = None
        self.boost_visualization: bool | None = None
        self.permanent_bluetooth: bool | None = None
        self.target_changed_on_device: bool | None = None
        self.brightness: int | None = None
        self.vibration: bool | None = None
        self.boost_timeout_disabled: bool | None = None
        self.heat_time: int | None = None
        self.charging_time: int | None = None
        self.color: str | None = None
        # None until the firmware reply (spec §3.1) has said which mode it is in.
        self.bootloader_mode: bool | None = None
        self.invalid_application: bool | None = None
        self.invalid_bootloader: bool | None = None
        self.find_mode: bool | None = None
        # The last raw frame per command, and each changed status frame with the
        # time.monotonic() it was first seen at.
        self.latest_frames: dict[int, bytes] = {}
        self.status_history: deque[tuple[float, bytes]] = deque(
            maxlen=STATUS_HISTORY_LENGTH
        )

    def record_frame(self, frame: bytes) -> None:
        """Keep a raw frame for the diagnostics, malformed ones included."""
        if not frame or frame[0] not in _RECORDED_COMMANDS:
            return
        if frame[0] == CMD_STATUS and frame != self.latest_frames.get(CMD_STATUS):
            self.status_history.append((time.monotonic(), frame))
        self.latest_frames[frame[0]] = frame

    @property
    def auto_off_at(self) -> datetime | None:
        """When the heater switches off by itself; None while nothing counts down."""
        return self._auto_off.ends_at

    def _update_auto_off(self) -> None:
        self._auto_off.update(
            self.auto_off_countdown,
            heating=self.heater is True,
            now=datetime.now(UTC),
        )

    @property
    def boost_mode(self) -> bool | None:
        """Whether the heater is in boost mode."""
        if self.heater_mode is None:
            return None
        return self.heater_mode == HEATER_MODE_BOOST

    @property
    def superboost_mode(self) -> bool | None:
        """Whether the heater is in superboost mode."""
        if self.heater_mode is None:
            return None
        return self.heater_mode == HEATER_MODE_SUPERBOOST

    @property
    def is_boosting(self) -> bool:
        """Whether the reported target is a boosted one (spec §2.5)."""
        return self.heater_mode in (HEATER_MODE_BOOST, HEATER_MODE_SUPERBOOST)

    def _base_target(self, status: QvapStatus) -> int:
        """
        Work out the target without the boost the device adds to it (spec §2.5).

        Superboost adds both offsets, but was only seen entered from a boost, and
        a target at the top of the range may have been cut off there; the last
        known target, if any, stands then.
        """
        reported = status.target_temp
        if not self.is_boosting:
            return reported
        if self.set_temp is not None and (
            self.superboost_mode or reported >= self.MAX_TEMP
        ):
            return self.set_temp
        base = reported - status.boost
        return base - status.superboost if self.superboost_mode else base

    @property
    def heater_mode_name(self) -> str | None:
        """The heater mode as an enum state."""
        if self.heater_mode is None or self.heater_mode >= len(HEATER_MODE_OPTIONS):
            return None
        return HEATER_MODE_OPTIONS[self.heater_mode]

    @property
    def firmware_generation(self) -> tuple[int, int] | None:
        """(major, minor) of the application firmware, None until known."""
        return parse_qvap_firmware(self.firmware_version)

    @property
    def has_bluetooth_features(self) -> bool | None:
        """Whether permanent Bluetooth and find-device can be used; None if unknown."""
        if self.BLUETOOTH_FEATURES_FIRMWARE is None:
            return True
        generation = self.firmware_generation
        return (
            None
            if generation is None
            else generation >= self.BLUETOOTH_FEATURES_FIRMWARE
        )

    @property
    def is_heating(self) -> bool | None:
        """
        Whether the heater is working towards its setpoint.

        A Venty was seen heating without a current temperature (spec §2.4); then
        the device's own "setpoint reached" bit is all there is to go by.
        """
        if self.heater_state and self.current_temp is None:
            return None if self.at_temperature is None else not self.at_temperature
        return super().is_heating

    @property
    def reached_without_reading(self) -> bool:
        """
        Whether "setpoint reached" stands in for a missing reading (spec §2.4).

        The heater and target must be the device's own confirmed values: while a
        write is pending the bit still describes the state before it.
        """
        return (
            self.current_temp is None
            and self.heater is True
            and not self.heater_needs_write
            and not self.set_temp_needs_write
            and self.at_temperature is True
        )

    def apply_status(self, status: QvapStatus) -> None:
        """Take over a command-0x01 reply (spec §2.1, §2.3)."""
        self.current_temp = status.current_temp
        self.boost_temp = status.boost
        self.superboost_temp = status.superboost
        self.battery = status.battery
        self.auto_off_countdown = status.countdown
        self.heater_mode = status.heater_mode
        self.set_temp = self._base_target(status)
        self.heater = status.heater_mode != HEATER_MODE_OFF
        self._update_auto_off()
        self.charging = status.charging
        bits = status.settings
        self.showing_celsius = not bits & BIT_FAHRENHEIT
        self.at_temperature = bool(bits & BIT_SETPOINT_REACHED)
        self.charge_optimization = bool(bits & BIT_CHARGE_OPTIMIZATION)
        self.target_changed_on_device = bool(bits & BIT_TARGET_CHANGED)
        self.charge_limit = bool(bits & BIT_CHARGE_LIMIT)
        visualization = bool(bits & BIT_BOOST_VISUALIZATION)
        self.boost_visualization = (
            not visualization if self.INVERT_BOOST_VISUALIZATION else visualization
        )
        if status.settings2 is not None:
            self.permanent_bluetooth = bool(status.settings2 & BIT2_PERMANENT_BLUETOOTH)

    def apply_firmware(self, firmware: QvapFirmware) -> None:
        """Take over a command-0x02 reply (spec §3.1)."""
        self.firmware_version = firmware.firmware_version
        self.bootloader_version = firmware.bootloader_version
        self.bootloader_mode = not firmware.application_running
        self.invalid_application = firmware.invalid_application
        self.invalid_bootloader = firmware.invalid_bootloader

    def forget_mode(self) -> None:
        """Treat the mode as unknown until the next firmware reply (spec §3.1)."""
        self.bootloader_mode = None

    def apply_usage(self, usage: QvapUsage) -> None:
        """Take over a command-0x04 reply (spec §3.2)."""
        self.heat_time = usage.heater_minutes
        self.charging_time = usage.charging_minutes

    def apply_identity(self, identity: QvapIdentity) -> None:
        """Take over a command-0x05 reply (spec §3.3)."""
        if identity.serial is not None:
            self.serial_number = identity.serial
        if identity.color_index is not None:
            self.color = _COLOR_BY_INDEX.get(identity.color_index, "black")

    def apply_settings6(self, settings: QvapSettings) -> None:
        """Take over a command-0x06 reply (spec §3.4)."""
        self.brightness = settings.brightness
        self.vibration = settings.vibration
        self.boost_timeout_disabled = settings.boost_timeout_disabled


class VentyData(QvapData):
    """A Venty: no colour; permanent Bluetooth and find-device need V01.12."""

    family = DeviceFamily.VENTY
    BLUETOOTH_FEATURES_FIRMWARE = (1, 12)
    capabilities = _SHARED_CAPABILITIES


class VeazyData(QvapData):
    """A Veazy: inverted visualisation bit, colour."""

    family = DeviceFamily.VEAZY
    INVERT_BOOST_VISUALIZATION = True
    capabilities = _SHARED_CAPABILITIES | {VolcanoSensor.COLOR}
