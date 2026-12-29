# Storz & Bickel for Home Assistant

Your vaporizer on your dashboard: see the temperature, set it in one tap, and get told when it is ready. For the Volcano Hybrid, Crafty, Venty and Veazy, over Bluetooth.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./resources/climate_entity_dark.png">
  <img alt="The Volcano Hybrid as a climate entity, heating to 185 °C" src="./resources/climate_entity_light.png" width="420">
</picture>

**[Try it in your browser](https://savagenl.github.io/home-assistant-volcano-hybrid/)**, then copy the dashboard you like. Scripts and automations are one click to import.

## What you get

- <ha-icon icon="mdi:thermometer"></ha-icon> **The temperature, at a glance and in one tap.** A thermostat card works out of the box; presets jump straight to the temperatures you use.
- <ha-icon icon="mdi:bell-ring-outline"></ha-icon> **Know when it is ready.** The *Ready* sensor turns on the moment the device says it has reached temperature: flash a light or send a notification.
- <ha-icon icon="mdi:fan"></ha-icon> **Bag and whip sessions** on the Volcano, with scripts that run the pump for as long as you set.
- <ha-icon icon="mdi:battery-high"></ha-icon> **Battery and charging** of the portable devices.
- <ha-icon icon="mdi:wrench-outline"></ha-icon> **Fault reporting**: the Volcano's own error log, read out and named.

## Devices

- <ha-icon icon="mdi:check-decagram"></ha-icon> **Volcano Hybrid**: tested on hardware
- <ha-icon icon="mdi:check-decagram"></ha-icon> **Crafty+**: tested on hardware
- <ha-icon icon="mdi:flask-outline"></ha-icon> **Venty and Veazy**: reading and setting the temperature seen working, other controls not yet tested
- <ha-icon icon="mdi:flask-outline"></ha-icon> **Crafty**: supported, not yet tested on hardware

Own a Crafty, Venty or Veazy? [Tell us how it works](https://github.com/SavageNL/home-assistant-volcano-hybrid/issues/new/choose), with its diagnostics download: that is how it becomes tested.

<ha-alert alert-type="warning" title="Stay with your device">
Do not leave the device unattended while using this integration. A lost Bluetooth connection means losing control until it reconnects.
</ha-alert>

## Get started

1. Install, then restart Home Assistant.
2. Switch on your device. With a Bluetooth adapter or an ESPHome Bluetooth proxy in range, Home Assistant finds it.
3. Add it, then pick a dashboard from the [website](https://savagenl.github.io/home-assistant-volcano-hybrid/dashboards/).

## Reference

<details>
<summary><b>Volcano Hybrid: every entity</b></summary>

This integration adds a `climate` entity to control the Volcano Hybrid:

It shows the following information and allows these controls:
- Current temperature (read-only)
- Target temperature
- Set directly or increase value in 1 degree steps
- Enable/disable heating
- Enable/disable fan
- Whether it is heating up, holding temperature, or cooling down after being switched off (the `hvac_action` attribute: the card shows *Heating* while it works towards the target, *Heat* once it is holding, and *Idle* while it cools with its display still lit)

There is also a **Ready** binary sensor, which is on once the vaporizer reports it reached the target temperature. It is the device's own "temperature reached" signal passed through unchanged, which is what makes it the right thing to wait on: it is the same signal that drives the device's vibration alert, so it turns on exactly when the Volcano tells you it is ready.

Being the device's own signal, it also inherits the device's idea of "reached": a target change of 2 °C or less never turns it off, and it stays on while the device coasts down after you lower the target or switch the heater off. For "is it actually working towards the target right now", use `hvac_action` instead.

Additionally, there are the following configuration/diagnostic entities:
- The auto off time setting (configurable)
- Led brightness (configurable)
- Whether the device is showing temperature in Celsius or Fahrenheit (configurable)
- Whether vibration is enabled (configurable)
- The total heating time
- Whether the auto off timer is enabled (this arms when the target temperature is reached)
- Whether the heater is running and whether the pump is running
- A heater/pump fault sensor (the device reports a timing fault in its heater control, which stops both the heater and the pump)
- Whether the device is in its service/burn-in mode (it heats itself to 230 °C for ten minutes)
- The raw status registers 1/2/3 and error history 1/2, as hex, for diagnosing faults (see [the BLE spec](VOLCANO_BLE_SPEC.md)), plus status registers 4/5 — the device's two remaining status words, which nothing decodes yet and which stay empty on a device that does not report them
- A last fault sensor, which reads that error history rather than reprinting it: it names the newest fault the device logged, and its attributes carry the rest of the log both decoded and raw
- The device connected state
- A reconnect button (connects immediately)
- A delayed reconnect button (disconnects, then reconnects after a short delay so a better Bluetooth path can be chosen)
- An auto-connect switch (enable/disable automatic connecting; see *Connecting* below)
- The rssi from the last ble message

Most of these are disabled by default; enable them under the device page in **Settings** → **Devices & services**.

</details>
<details>
<summary><b>Crafty / Crafty+: every entity</b></summary>

A user has confirmed a Crafty+ reads and controls correctly (firmware V03.25); the original Crafty is untested on hardware. The `climate` entity sets the target temperature and switches the heater; there is no fan, so no fan modes. Entities:
- Battery (sensor)
- Auto off at (sensor, when the heater switches off by itself; unknown while nothing counts down)
- Auto off countdown (sensor, in seconds; disabled by default, it adds a database row every second)
- Total heat time (sensor)
- Ready (binary sensor, on once the target temperature is reached)
- Heater running (binary sensor)
- Boost and Superboost (binary sensors)
- Error and Needs factory reset (binary sensors)
- Find mode active (binary sensor)
- Charging (binary sensor; experimental — the vendor app has no charging indicator, so this uses a value only community apps read)
- Boost temperature (configurable)
- LED Brightness (configurable)
- Auto off time (configurable)
- Vibration enabled (configurable)
- Charge LED (configurable)
- Permanent Bluetooth (configurable; see *Sleeping devices* under *Connecting* below)
- Find device (button, makes the device buzz)
- Battery health, charge cycles and discharge cycles; battery voltage and battery current (disabled by default, they change every poll)
- Status register 1/2, System status and Battery status 1/2 as hex, for diagnosing faults (see [the Crafty spec](CRAFTY_BLE_SPEC.md))
- The device connected state, signal strength and connected address, the reconnect buttons and the auto-connect switch, as on the Volcano

Below firmware V02.51 the Crafty does not expose its settings characteristics, so there the integration can only monitor and control the temperature and heater. There is no firmware update entity for the Crafty.

</details>
<details>
<summary><b>Venty / Veazy: every entity</b></summary>

Experimental. A Venty (firmware V01.11 and V01.13) and a Veazy (V01.03) have been seen reporting their state and taking a target temperature; the other controls are untested on hardware. The `climate` entity sets the target temperature and switches the heater; there is no fan, so no fan modes. Neither reported a current temperature, so the thermostat shows none and *Ready* is what tells you it is at its target. Entities:
- Battery (sensor)
- Auto off at (sensor, when the heater switches off by itself; unknown while nothing counts down)
- Auto off countdown (sensor, in seconds; disabled by default, it adds a database row every second)
- Heater mode (sensor)
- Total heat time and Total charging time (sensors)
- Colour (sensor, Veazy only)
- Ready (binary sensor)
- Heater running and Charging (binary sensors)
- Boost and Superboost (binary sensors)
- Target changed on device (binary sensor)
- Bootloader mode (binary sensor; while the device is in its bootloader it is reported but never controlled)
- Permanent Bluetooth (configurable; on the Venty from firmware V01.12, see *Sleeping devices* under *Connecting* below)
- Boost temperature and Superboost temperature (configurable)
- Display brightness (configurable)
- Showing celsius (configurable)
- Vibration enabled (configurable)
- Charge optimization and Charge limit (configurable)
- Boost visualization (configurable)
- Boost timeout disabled (configurable)
- Find device (button; on the Venty from firmware V01.12)
- Firmware (update entity; it reports the installed version, no newer version is known yet)
- The device connected state, signal strength and connected address, the reconnect buttons and the auto-connect switch, as on the Volcano

These devices are polled every second while connected (see [the Venty spec](VENTY_BLE_SPEC.md)).

</details>
<details>
<summary><b>Connecting, sleeping devices and settings</b></summary>

By default this integration connects to a device as soon as it sees one (after it has been set up).
This means updates from the device trigger updates in Home Assistant instantly, but it also means no other Bluetooth client can control the device while Home Assistant holds the connection (the Volcano stops advertising once connected).
The portable devices sleep when idle, so they are connected when they wake up; see *Sleeping devices* under *Connecting* below.

You can control this behavior:

- **Auto connect** switch — turn it off to release the device so the official app or another Bluetooth client can connect. Commands you send from Home Assistant (and the reconnect buttons) still connect on demand. Turn it back on to resume automatic connecting. The setting is remembered across restarts.
- **(Re)connect** button — connects immediately.
- **(Re)connect after delay** button — disconnects and reconnects after the configured delay, leaving time for a fresh advertisement so the strongest Bluetooth proxy can take the connection.

**Sleeping devices**

The portable devices (Crafty, Venty, Veazy) switch Bluetooth off when idle to save battery. Their entities show *unavailable* until the device wakes and advertises again, at which point the integration connects as usual. Turning on *Permanent Bluetooth* (Crafty, Veazy, Venty from firmware V01.12) keeps them reachable, at the cost of battery life.

**Configuration**

The connect timing is configurable via the integration's options (**Settings** → **Devices & services** → **Storz & Bickel** → **Configure**):

- **Auto-connect delay** (default `1` second) — how long to wait after seeing the device before connecting automatically. A short wait lets every Bluetooth proxy report the advertisement so the best path is chosen instead of the first one to see it. Keep this low.
- **Delayed reconnect delay** (default `11` seconds) — how long the *(Re)connect after delay* button stays disconnected before reconnecting. The Volcano advertises roughly every 10 seconds while idle, so the default guarantees at least one fresh advertisement.

</details>
<details>
<summary><b>Safety: what is retried</b></summary>

Turn-off commands are retried, turn-on commands are not:

- Temperature commands **are** retried every second (while the device is on) when they don't appear to get set.
- On-commands (fan on, heater on) **are not** retried. If they fail, they fail.
- Off-commands **are** retried (as long as the device is on, but if they fail, it stays on).

None of this protects you from losing control when Bluetooth fails, so do not leave the device unattended.

</details>
<details>
<summary><b>Troubleshooting</b></summary>

**The device is not discovered**

- Volcano: make sure it is plugged in; its Bluetooth stays available even when the heater and fan are off.
- Crafty, Venty and Veazy: wake the device (switch it on or press a button) so it advertises; they switch Bluetooth off when idle, see *Sleeping devices* under *Connecting* below.
- Make sure a [Bluetooth adapter or ESPHome Bluetooth proxy](https://www.home-assistant.io/integrations/bluetooth/) is set up in Home Assistant and within range of the device.
- The official Storz & Bickel app (or any other Bluetooth client) may be holding the connection. Close the app and try again.

**The entities show as unavailable**

The Bluetooth connection to the device was lost. The integration reconnects automatically as soon as the device is seen again (unless the `Auto connect` switch is off — see *Connecting* below); the diagnostic `Connected` binary sensor and `Signal strength` sensor (disabled by default) can help spot range issues. Pressing the `(Re)connect` button forces a new connection attempt.

**Commands fail with "the device is not connected"**

The command could not be delivered because the device is currently disconnected. Wait for it to reconnect (or press the `(Re)connect` button) and try again.

</details>
<details>
<summary><b>Removing the integration</b></summary>

This integration follows standard integration removal:

1. Go to **Settings** → **Devices & services** and select the **Storz & Bickel** integration.
2. Open the three-dot menu of the config entry and select **Delete**.

After removal the device keeps working standalone; no settings on the device itself need to be reset. If you installed it from the Marketplace you can remove it there too.

</details>

The Bluetooth protocols are written down in [VOLCANO_BLE_SPEC.md](VOLCANO_BLE_SPEC.md), [CRAFTY_BLE_SPEC.md](CRAFTY_BLE_SPEC.md) and [VENTY_BLE_SPEC.md](VENTY_BLE_SPEC.md).
