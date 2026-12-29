"""Tests for the Venty/Veazy state decoded from frames."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.volcano_hybrid.volcano_ble import qvap_frames as f
from custom_components.volcano_hybrid.volcano_ble.const import (
    DeviceFamily,
    VolcanoSensor,
)
from custom_components.volcano_hybrid.volcano_ble.qvap_data import (
    VeazyData,
    VentyData,
)

from . import FakeDevice


def _status(**overrides: int | bool | None) -> f.QvapStatus:
    values: dict[str, Any] = {
        "current_temp": 184,
        "target_temp": 186,
        "boost": 10,
        "superboost": 20,
        "battery": 85,
        "countdown": 120,
        "heater_mode": 2,
        "charging": True,
        "settings": f.BIT_SETPOINT_REACHED | f.BIT_CHARGE_OPTIMIZATION,
        "settings2": f.BIT2_PERMANENT_BLUETOOTH,
    }
    values.update(overrides)
    return f.QvapStatus(**values)


def test_apply_status_on_a_venty() -> None:
    """Every status field lands in the data, and settings2 only when present."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    data.apply_status(_status())
    assert data.current_temp == 184
    assert data.set_temp == 176  # 186 with the boost of 10 in it
    assert data.boost_temp == 10
    assert data.superboost_temp == 20
    assert data.battery == 85
    assert data.auto_off_countdown == 120
    assert data.heater is True
    assert data.heater_mode == 2
    assert data.heater_mode_name == "boost"
    assert data.boost_mode is True
    assert data.superboost_mode is False
    assert data.charging is True
    assert data.at_temperature is True
    assert data.showing_celsius is True
    assert data.charge_optimization is True
    assert data.charge_limit is False
    assert data.boost_visualization is False
    assert data.target_changed_on_device is False
    assert data.permanent_bluetooth is True

    data.apply_status(_status(heater_mode=0, settings=f.BIT_FAHRENHEIT, settings2=None))
    assert data.heater is False
    assert data.heater_mode_name == "off"
    assert data.showing_celsius is False
    assert data.permanent_bluetooth is True  # unchanged when the frame omits it


@pytest.mark.parametrize("raw", [0, 0xFFFF])
def test_setpoint_bit_stands_in_for_a_missing_reading(raw: int) -> None:
    """Without a current temperature, the device's own bit decides (spec §2.4)."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data

    def apply(settings: int, mode: int = 1) -> None:
        # 15 bytes: V01.11 sends no settings2.
        frame = bytes([1, 0, *raw.to_bytes(2, "little"), *(1880).to_bytes(2, "little")])
        frame += bytes([5, 10, 26, 102, 0, mode, 0, 0, settings])
        data.apply_status(f.parse_status(frame))

    apply(0)
    assert data.current_temp is None
    assert data.permanent_bluetooth is None
    assert data.is_heating is True
    assert data.reached_without_reading is False

    apply(f.BIT_SETPOINT_REACHED)
    assert data.is_heating is False
    assert data.reached_without_reading is True

    # The bit says nothing about a target the device has not taken yet.
    data.set_temp_write = 200
    assert data.reached_without_reading is False
    data.clear_open_writes()

    apply(f.BIT_SETPOINT_REACHED, mode=0)
    assert data.is_heating is False
    assert data.reached_without_reading is False
    # Nor about a heater that has not confirmed it is on.
    data.heater_write = True
    assert data.reached_without_reading is False


def test_a_reading_wins_over_the_setpoint_bit() -> None:
    """With a current temperature the bit, which can be stale, is not used."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    data.apply_status(_status(heater_mode=1))
    assert data.at_temperature is True
    assert data.is_heating is True
    assert data.reached_without_reading is False


def test_heating_is_unknown_without_reading_or_setpoint_bit() -> None:
    """Nothing is claimed before the first status."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    data.heater = True
    assert data.is_heating is None


def test_mode_properties_are_unknown_before_a_status() -> None:
    """Nothing is claimed about the heater mode until a status arrives."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    assert data.boost_mode is None
    assert data.superboost_mode is None
    assert data.heater_mode_name is None
    data.apply_status(_status(heater_mode=3))
    assert data.superboost_mode is True
    assert data.heater_mode_name == "superboost"
    data.apply_status(_status(heater_mode=7))
    assert data.heater_mode_name is None


def test_veazy_inverts_the_visualization_bit() -> None:
    """The Veazy stores the visualisation bit inverted (spec §2.3)."""
    data: VeazyData = FakeDevice(DeviceFamily.VEAZY).data
    data.apply_status(_status(settings=f.BIT_BOOST_VISUALIZATION))
    assert data.boost_visualization is False
    data.apply_status(_status(settings=0))
    assert data.boost_visualization is True


def test_apply_firmware_and_bootloader_mode() -> None:
    """A cleared application bit means the device sits in its bootloader."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    data.apply_firmware(f.QvapFirmware(True, False, False, "V01.09", "V00.05"))
    assert data.firmware_version == "V01.09"
    assert data.bootloader_version == "V00.05"
    assert data.bootloader_mode is False
    data.apply_firmware(f.QvapFirmware(False, True, False, "V01.09", "V00.05"))
    assert data.bootloader_mode is True
    assert data.invalid_application is True


def test_apply_usage_identity_and_settings6() -> None:
    """Usage counters, serial, colour and the 0x06 settings are taken over."""
    data: VeazyData = FakeDevice(DeviceFamily.VEAZY).data
    data.apply_usage(f.QvapUsage(150, 40))
    assert data.heat_time == 150
    assert data.charging_time == 40
    data.apply_identity(f.QvapIdentity("VZ654321", 3))
    assert data.serial_number == "VZ654321"
    assert data.color == "pink"
    data.apply_identity(f.QvapIdentity("VZ654321", 9))
    assert data.color == "black"
    data.apply_identity(f.QvapIdentity("VZ654321", None))
    assert data.color == "black"  # unchanged when the frame omits it
    data.apply_settings6(f.QvapSettings(7, True, False))
    assert data.brightness == 7
    assert data.vibration is True
    assert data.boost_timeout_disabled is False


def test_capabilities_differ_between_venty_and_veazy() -> None:
    """Both have the permanent-Bluetooth switch; only the Veazy reports a colour."""
    venty = FakeDevice(DeviceFamily.VENTY).data
    veazy = FakeDevice(DeviceFamily.VEAZY).data
    assert VolcanoSensor.PERMANENT_BLUETOOTH in venty.capabilities
    assert VolcanoSensor.PERMANENT_BLUETOOTH in veazy.capabilities
    assert VolcanoSensor.COLOR in veazy.capabilities
    assert VolcanoSensor.COLOR not in venty.capabilities
    assert venty.model_name == "Venty"
    assert veazy.model_name == "Veazy"


@pytest.mark.parametrize(
    ("family", "firmware", "expected"),
    [
        (DeviceFamily.VENTY, None, None),
        (DeviceFamily.VENTY, "V01.11", False),
        (DeviceFamily.VENTY, "V01.12", True),
        (DeviceFamily.VENTY, "V02.00", True),
        (DeviceFamily.VENTY, "garbage", None),
        (DeviceFamily.VEAZY, None, True),
    ],
)
def test_bluetooth_features_follow_the_firmware(
    family: DeviceFamily, firmware: str | None, expected: bool | None
) -> None:
    """The Venty gets them from V01.12, the Veazy always (spec §5)."""
    data = FakeDevice(family).data
    data.firmware_version = firmware
    assert data.has_bluetooth_features is expected


def test_identity_without_a_serial_keeps_the_known_one() -> None:
    """A special-mode 0x05 reply does not wipe the serial from the GAP name."""
    data = FakeDevice(DeviceFamily.VENTY).data
    data.serial_number = "VY123456"
    data.apply_identity(f.QvapIdentity(serial=None, color_index=None))
    assert data.serial_number == "VY123456"


def test_current_temperature_above_the_target_range_is_kept() -> None:
    """A Venty reading past the 210 °C target maximum (superboost) is kept."""
    data = FakeDevice(DeviceFamily.VENTY).data
    data.current_temp = 220
    assert data.current_temp == 220
    data.current_temp = 231
    assert data.current_temp is None
    assert data.MAX_TEMP == 210


def test_auto_off_at_follows_the_countdown() -> None:
    """The countdown has to be seen running, and ends with the heater."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    data.apply_status(_status(countdown=119))
    assert data.auto_off_at is None
    data.apply_status(_status(countdown=118))
    assert data.auto_off_at is not None
    data.apply_status(_status(countdown=0, heater_mode=0))
    assert data.auto_off_at is None


def test_a_boost_leaves_the_target_alone() -> None:
    """The device adds the boost to the target it reports (spec §2.5)."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    data.apply_status(_status(target_temp=188, boost=5, heater_mode=1))
    assert data.set_temp == 188
    data.apply_status(_status(target_temp=193, boost=5, heater_mode=2))
    assert data.set_temp == 188
    # Moved with the buttons during the boost.
    data.apply_status(_status(target_temp=195, boost=5, heater_mode=2))
    assert data.set_temp == 190
    data.apply_status(_status(target_temp=190, boost=5, heater_mode=1))
    assert data.set_temp == 190


def test_a_boosted_target_that_cannot_be_worked_out() -> None:
    """In superboost, or cut off at the top, the last known target stands."""
    data: VentyData = FakeDevice(DeviceFamily.VENTY).data
    # Nothing is known yet: both offsets come off, 5 and 20.
    data.apply_status(_status(target_temp=208, boost=5, heater_mode=3))
    assert data.set_temp == 183
    data.apply_status(_status(target_temp=207, boost=5, heater_mode=1))
    data.apply_status(_status(target_temp=210, boost=5, heater_mode=2))
    assert data.set_temp == 207
    data.apply_status(_status(target_temp=209, boost=5, heater_mode=3))
    assert data.set_temp == 207


@pytest.mark.parametrize(
    ("family", "target", "frames"),
    [
        (
            DeviceFamily.VENTY,
            195,
            [
                "010000809e07050a377700010000ea000100",
                "01000080d007050a377700020000fa000100",
                "010000803408050a367700030000f8000100",
                "010000803408050a366c00030000fa000100",
            ],
        ),
        (
            DeviceFamily.VEAZY,
            190,
            [
                "010000806c07050a265700010000aa000000",
                "010000809e07050a267700020000b8000000",
                "010000800208050a267700030000b8000000",
                "010000800208050a256f00030000ba000000",
            ],
        ),
    ],
)
def test_boost_then_superboost_as_recorded(
    family: DeviceFamily, target: int, frames: list[str]
) -> None:
    """The target stands through a boost and a superboost (#112, spec §2.5)."""
    data = FakeDevice(family).data
    for frame in frames:
        data.apply_status(f.parse_status(bytes.fromhex(frame)))
        assert data.set_temp == target
        assert data.current_temp is None
        assert data.boost_visualization is True
    assert data.superboost_mode is True
    assert data.reached_without_reading is True


def test_superboost_seen_first_on_a_veazy() -> None:
    """Connecting during a superboost still gives the base target (spec §2.5)."""
    data = FakeDevice(DeviceFamily.VEAZY).data
    frame = bytes.fromhex("010000800208050a256f00030000ba000000")
    data.apply_status(f.parse_status(frame))
    assert data.set_temp == 190
