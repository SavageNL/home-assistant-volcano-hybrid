# Venty / Veazy — BLE protocol specification

Everything known about how a Storz & Bickel **Venty** and **Veazy** talk over Bluetooth Low
Energy. The vendor calls this protocol family *Qvap* in its code and the two devices share
it entirely; the few places they differ are called out. Written up the same way as
[`VOLCANO_BLE_SPEC.md`](VOLCANO_BLE_SPEC.md) and [`CRAFTY_BLE_SPEC.md`](CRAFTY_BLE_SPEC.md).

This is a **desk decode**, checked against diagnostics downloads from one real Venty and
one real Veazy (§2.4, §2.5). Nobody involved in this integration owns either device; every claim carries a tag saying
where it came from.

| Tag | Meaning |
|---|---|
| **CONFIRMED** | Read from the vendor's own web app (`js/qvap.js` from `app.storz-bickel.com`, v3.4.1 and re-checked against v3.5.1), the only client Storz & Bickel ship. |
| **STRONG** | Consistent across the vendor app and an independent implementation that has been run against a real Venty (storz-rs, §9), or inferred from how the app displays a value. |
| **SPECULATIVE** | Plausible from naming or from a sibling device; must be confirmed on hardware before anything depends on it. |

---

## 1. Transport

| | |
|---|---|
| Radio | Bluetooth LE, GATT server on the device |
| Advertised name | `S&B VY<serial>` for a Venty, `S&B VZ<serial>` for a Veazy — CONFIRMED that the app detects the model by `includes("S&B VY")` / `includes("S&B VZ")`; the serial suffix is STRONG (the app takes `name.split(" ")[1]` as the serial, and cmd `0x05` returns the same `VY`/`VZ` prefix + six characters) |
| Advertised service | `00000000-5354-4f52-5a26-4249434b454c` — CONFIRMED (the app's discovery filter) |
| Manufacturer ID | not used by the app. Whether the advertisement carries `1736` is SPECULATIVE |
| Connections | one central at a time (STRONG) |
| Power | battery. Bluetooth is switched off when the device sleeps unless *permanent Bluetooth* (§5.4, settings2 bit 0) is enabled — CONFIRMED that the setting exists |

Like the Crafty, and unlike the Volcano, **a Venty is usually unreachable**: it advertises
only while awake. A Home Assistant integration has to treat long absences as normal.

### 1.1 One characteristic, framed commands

This is not a "one characteristic per value" GATT like the Volcano and Crafty. Everything
goes through a single characteristic (CONFIRMED):

| | UUID |
|---|---|
| Service | `00000000-5354-4f52-5a26-4249434b454c` (the same `STORZ&BICKEL` ASCII base as the Volcano) |
| Control characteristic | `00000001-5354-4f52-5a26-4249434b454c` — write + notify |
| Generic Access → Device Name | service `00001800-0000-1000-8000-00805f9b34fb` (standard Bluetooth SIG), characteristic `00002a00-0000-1000-8000-00805f9b34fb`, read once for the serial (CONFIRMED; the app tolerates it being absent) |

The client **writes a frame** whose first byte is a command id; the device **notifies a frame
back** with the same command id in byte 0. Frames are 20 bytes for command `0x01` and most
others, 7 bytes for command `0x06` (CONFIRMED — the app allocates exactly those sizes). A
notify carries the *whole* state for that command, so a write of one field is answered with
a full status frame.

Writes use *write with response* when the browser supports it and plain `writeValue`
otherwise (CONFIRMED); storz-rs uses *write without response* against a real Venty and
works (STRONG that either is accepted).

### 1.2 The device does not push — the client polls

The vendor app sends command `0x01` (mask `0`) **every 500 ms** for as long as it is
connected, substituting command `0x04` every 31st tick (CONFIRMED — `periodicIntervalFunc`).
reactive-volcano-app does the same at 500 ms. Nothing observed shows the device notifying on
its own after the initial replies; treat unsolicited notifications as **SPECULATIVE** and
poll. This is the single biggest architectural difference from the Volcano for an
integration built around push.

---

## 2. Frame layout for command `0x01` — status

All multi-byte numbers are little-endian. Temperatures are °C ×10.

### 2.1 Notify (device → client), length ≥ 15 (17 with settings2)

| Byte | Meaning | Encoding | Confidence |
|---|---|---|---|
| 0 | command id `0x01` | | CONFIRMED |
| 1 | mask (echo; unused on read) | | CONFIRMED |
| 2–3 | **Current temperature** | uint16, °C ×10 | Position and scale CONFIRMED (the app's `updateCurrTemperatureMobile((b2 + b3*256)/10)`), but **do not rely on it holding a reading**: §2.4 |
| 4–5 | **Target temperature** | uint16, °C ×10; 40–210 °C | CONFIRMED |
| 6 | **Boost offset** | uint8, °C, added to the target in boost mode; app clamps 1–99 | CONFIRMED |
| 7 | **Superboost offset** | uint8, °C; app clamps 1–99 | CONFIRMED |
| 8 | **Battery level** | uint8, percent | CONFIRMED |
| 9–10 | **Auto-off countdown** | seconds. The app adds the two bytes (`b9 + b10`) and draws a bar out of 120 s; storz-rs reads uint16 LE. The two agree while `b10 = 0`, which is always the case if the countdown never exceeds 255 s. Read it as **uint16 LE** (STRONG); the full countdown is **120 s** (STRONG — the app's bar) |
| 11 | **Heater mode** | `0` off, `1` heating, `2` boost, `3` superboost | CONFIRMED |
| 12 | unknown | | — |
| 13 | **Charger connected** | `> 0` = charging | CONFIRMED |
| 14 | **Settings** bit field, §2.3 | | CONFIRMED |
| 15 | settings write-mask (echo) | | CONFIRMED |
| 16 | **Settings2** bit field, §2.3 | only present when length ≥ 17 | CONFIRMED |
| 17 | settings2 write-mask (echo) | | CONFIRMED |
| 18–19 | unknown | | — |

### 2.2 Write (client → device)

Byte 1 selects which fields the device should take from the frame; the rest is the same
layout. Everything not selected by the mask is ignored (CONFIRMED — the app leaves the rest
zero).

| Mask bit | Value | Fields applied | Confidence |
|---|---|---|---|
| 1 | `0x02` | target temperature, bytes 4–5 | CONFIRMED |
| 2 | `0x04` | boost offset, byte 6 | CONFIRMED |
| 3 | `0x08` | superboost offset, byte 7 | CONFIRMED |
| 4 | `0x10` | auto-off countdown, bytes 9–10 | **SPECULATIVE** — storz-rs and reactive-volcano-app send it; the vendor app's `writeAutoOffCountdownQVap` is an empty stub, so the vendor never writes it |
| 5 | `0x20` | heater mode, byte 11 | CONFIRMED for `0` and `1`. The app only ever toggles between off and `1`; writing `2`/`3` to enter boost is SPECULATIVE (storz-rs offers it, untested) |
| 7 | `0x80` | settings: byte 14 = new bit values, byte 15 = which bits; settings2: byte 16 = values, byte 17 = which bits | CONFIRMED |

Bits 0 and 6 of the mask are unused by every known client.

A settings write is therefore a masked update: to enable *charge optimisation* the app sends
`byte14 = 0x08, byte15 = 0x08`; to disable it `byte14 = 0x00, byte15 = 0x08` (CONFIRMED).

### 2.3 Settings bits (byte 14) and settings2 bits (byte 16)

| Byte | Bit | Mask | Meaning | Confidence |
|---|---|---|---|---|
| 14 | 0 | `0x01` | Display unit: `1` = Fahrenheit, `0` = Celsius. Temperatures over BLE stay in °C regardless (CONFIRMED — the app converts for display only) | CONFIRMED |
| 14 | 1 | `0x02` | **Setpoint reached** (read-only) | CONFIRMED |
| 14 | 2 | `0x04` | Factory reset (write `1` with mask `0x04`; the app then rereads and shows 180 °C as the target) | CONFIRMED |
| 14 | 3 | `0x08` | Charge optimisation ("ecomode charge": slower charging, longer battery life) | CONFIRMED |
| 14 | 4 | `0x10` | **Target changed on the device** — the app only accepts a new target from the frame when this is set (or on first read), so it means the buttons moved the setpoint since the last write | STRONG |
| 14 | 5 | `0x20` | Charge limit ("ecomode voltage": stops short of 100 %, longer battery life) | CONFIRMED |
| 14 | 6 | `0x40` | Boost/superboost visualisation on the display. **Inverted on the Veazy**: `1` = off there | CONFIRMED |
| 16 | 0 | `0x01` | Permanent Bluetooth (device keeps BT on while asleep). The app offers the switch on every Veazy and, since v3.5.1, on a Venty running firmware V01.12 or newer (§5); both read it | CONFIRMED |

reactive-volcano-app and storz-rs treat bit 6 as also meaning *vibration*. The vendor app
does not: vibration is a command `0x06` field (§5.1). Trust the vendor.

### 2.4 Current temperature may be missing

A diagnostics download from a Venty on firmware V01.11 (issue #112), taken while it was
heating with *setpoint reached* set, had no usable current temperature: bytes 2–3 decoded
to 0 °C or to more than 230 °C (the download does not say which). The vendor app parses the
bytes but hides the label it writes them to while a Venty or Veazy is connected
(`hideCurrTemperature(true)`, CONFIRMED) and colours the *target* by the setpoint bit
instead; storz-rs labels the bytes "UNUSED" and reactive-volcano-app ignores them.

The value there is **`0x8000`** (3276.8 °C if decoded), meaning *not reported*: status
frames from an owner's Venty on V01.11 have it both idle and heating (lorek123/ha-snb#8, as
recorded in snb-ble 0.1.25), for example

```
01 00 00 80 08 07 0f 0f 31 77 00 01 00 00 d8 00
```

That is 16 bytes: target 180 °C, heater on, no settings2. It fits the download above. That
these devices never report a current temperature is therefore STRONG for the Venty on V01.11.
**Confirmed on V01.13** by our own raw frames: all 259 status frames in the later downloads
in issue #112 have `0x8000` there, while heating up, at the target and in boost. **The Veazy
is the same**: all 76 status frames of one on V01.03 have it too.

Without a reading a client has only settings bit 1 to tell whether the device is at its
target, and that bit can stay set through a small target increase (§2.5). The integration wants
it to hold for 5 s before it ends a wait. That covers the stale bit in the first reply to a
write, and gives a small increase, which may never clear it, some time to be reached.

The same download bears out the `0x02` string decode (`V01.11`, `B01.11`), replies to
`0x01`, `0x02`, `0x04`, `0x05`, `0x06` and `0x1D`, and the control characteristic taking both
write types. Its `0x01` reply carried no settings2, so it was shorter than 17 bytes. No
write was observed.

### 2.5 What a heat-up, target changes and a boost look like

From the `0x01` frames of one Venty on V01.13 and one Veazy on V01.03 (issue #112), with changes
made both on the device and over Bluetooth:

- **Setpoint reached** (settings bit 1) was clear during the heat-up and set at its end. A
  large increase clears it, a small one may not:

  | Increase of the reported target | Venty | Veazy |
  |---|---|---|
  | 1–4 °C, buttons | stayed set | not seen |
  | 5 °C, boost | stayed set (twice) | cleared, set again within 2–3 s |
  | 10 °C, boost to superboost | cleared, set again within 2–3 s | cleared, set again within 5 s |
  | 15 °C, over Bluetooth | cleared, set again after about 4 s | cleared, set again after about 7 s |

  It stays set while the heater is off, and clears when the heater switches on (seen on the
  Venty).
- **The reply to a write is ahead of the device.** It has the new target or heater mode, but
  still the old setpoint bit and countdown; those follow within the next poll. So right after
  a write *setpoint reached* describes the old target. The changes made with the buttons
  arrived complete in one frame.
- **Auto-off countdown** (bytes 9–10) stood still at 119 during the heat-up, counted down
  once a second after it, and went back to 119 on every target change and on the start of a
  boost, but not on its end. It also went back to 119 at other moments and then held for a
  few seconds, presumably while the owner was drawing.
- **Target** (bytes 4–5) *includes the boost* while the heater mode is `2`: it went from 188
  to 193 °C, with a boost offset of 5, in the same frame as the mode went from `1` to `2`,
  and back to 188 with the mode. In superboost (mode `3`) it includes **both offsets**: with
  boost 5 and superboost 10, the Veazy went from 190 to 195 to 205 °C, and the Venty from 195
  to 200 to 210 °C (which is also its maximum). Both entered superboost from a boost; entering
  it directly, and leaving it, were not seen.
- **Target changed on the device** (settings bit 4) was set by the buttons, a boost included,
  and cleared by a target written over Bluetooth, on both devices.
- **Settings bit 7** (`0x80`) was set in every frame of both devices. Its meaning is unknown.
- **Charger connected** (byte 13) was `3` on a charging Venty, not `1`.

A target written over Bluetooth was taken by both devices. The Venty's heater going on showed
the same half-updated first frame as those writes, so that was most likely a write as well.

These frames were 18 bytes long, settings2 included, on both devices.

---

## 3. Other commands

Every request is a 20-byte frame with just byte 0 set unless noted; the device answers with
a frame of the same id.

### 3.1 `0x02` — firmware info

Reply length ≥ 19 (CONFIRMED):

| Byte | Meaning |
|---|---|
| 1 | Application flags: bit 0 `0x01` = application running (else the device is in its **bootloader**), bit 4 `0x10` = invalid application, bit 5 `0x20` = invalid bootloader |
| 2–7 | **Firmware version, UTF-8**, six characters (e.g. `V01.09`). The app parses `(\d+)\.?(\d+)$` out of it for major/minor |
| 8–10 | unknown |
| 11–16 | **Bootloader version, UTF-8**, six characters |

storz-rs and reactive-volcano-app decode bytes 1–4 and 5–8 as four raw version bytes
each. That disagrees with the vendor app, which decodes strings at offsets 2 and 11, and the
regex it applies would not work on raw bytes. The vendor decode is CONFIRMED; the community
decode is wrong.

Bit 0 of byte 1 clear means *the device is sitting in the bootloader*, which happens after
an interrupted update or when the user holds the buttons to enter it. The app then prompts
for a firmware update. A client that is not going to flash should recognise this state and
report it, not try to control the device (heating commands are meaningless there).

### 3.2 `0x04` — usage counters

Reply length ≥ 20: bytes 1–3 = **heater runtime in minutes** (uint24 LE), bytes 4–6 =
**battery charging time in minutes** (uint24 LE). CONFIRMED.

### 3.3 `0x05` — serial and colour

Reply length > 17: bytes 15–16 = two-character prefix (`VY` / `VZ`), bytes 9–14 = six
characters; the app concatenates them as the serial (CONFIRMED). That layout holds when bytes
1 and 2 are both `0`. Otherwise the app (v3.5.1) treats the device as being in a *special
bootloader mode*: the serial is `VY`/`VZ` plus bytes 1–6, bytes 7–18 are a 12-byte chip UID
it reports to the vendor's server, and the colour byte is not meaningful (CONFIRMED). A client
that only wants the serial can keep the one from the GAP name in that case. Byte 18 (when present) =
**colour index**, decoded by the app only for the Veazy: `2` blue, `3` pink, `4` orange,
anything else black (CONFIRMED).

### 3.4 `0x06` — brightness, vibration, boost timeout (7-byte frame)

Request: `[0x06, mask, b2, 0, 0, b5, b6]`. Reply has the same layout (CONFIRMED):

| Mask bit | Byte | Meaning | Confidence |
|---|---|---|---|
| 0 (`0x01`) | 2 | Display brightness, **1–9** | CONFIRMED |
| 3 (`0x08`) | 5 | Vibration, `0`/`1` | CONFIRMED |
| 4 (`0x10`) | 6 | Boost/superboost **timeout disabled**, `0`/`1` (`1` = the boost never times out). Only offered on Venty firmware minor ≥ 8, always on the Veazy | CONFIRMED |

storz-rs calls byte 6 "boost timeout in seconds"; the vendor app writes a boolean and labels
it *timeout disabled*. Trust the vendor.

Reading all three: send `[0x06, 0, 0, 0, 0, 0, 0]`.

### 3.5 `0x0D` — find my device

`[0x0D, 0x01, …]` makes the device signal so it can be found (CONFIRMED). The reply has
the same id. Whether it is in find-mode is reported through `0x1D`. The app offers it
("Locate Device") on every Veazy and, since v3.5.1, on a Venty running firmware V01.12 or
newer (CONFIRMED); what older Venty firmware does with the frame is unknown.

### 3.6 `0x1D` — advertising info

Reply byte 1 bit 4 (`0x10`) = find-my-device mode active (CONFIRMED). Sent once on connect.

### 3.7 `0x03` / `0x23` — analysis

`0x03` runs the device's self-analysis; reply bytes 1 = error code, 2 = error category
(`4` = a fault was found and the app suggests an RMA) (CONFIRMED). `0x23` fetches a signing
key id used to upload the analysis dump. Since v3.5.1 the app also reads the ID of the key the
firmware is **signed** with from byte 2 of these replies (of a reply shorter than 19 bytes, or
of a longer one whose bytes 9–12 read `RELE` or `DEBG`), and sends it with the serial when it
asks the vendor's server which firmware is current (`POST /firmware`,
`device=…&action=version&serial=…&signKeyID=…`); the server answers per key (CONFIRMED). `0x00` with byte 1 = `3` / `8` streams 16 × 16-byte
pages of that dump. All of this exists to send data to Storz & Bickel's server and is of no
use to an offline client; documented so nobody mistakes the frames for something else.

### 3.8 Commands that must never be sent

| Frame | Effect |
|---|---|
| `[0x0C, 0x66, 0x33]` | **Switches the device into its bootloader** and disconnects. The application only starts again after a successful flash or a button press |
| `[0x01 or 0x30, 0x01..0x08, …]` | Bootloader page-write / erase / validate / start-application sequence (`0x30` prefix when updating the bootloader itself, `0x01` for the application) |
| `[0x01 or 0x30, 0x05, chunk]` | Bootloader chunk-size negotiation |
| `[0x01 or 0x30, 0x06]` | Connection-interval query — harmless by itself, but part of the update flow |

All CONFIRMED. The flashing protocol (2048-byte pages, 128-byte data packets, per-page IV,
status codes `1` next packet / `2` page done / `8` decrypt done / `0x13`, `0x22`, `0x23`,
`0x33`, `0x52`, `0x62` failures) is documented here only so that it is recognisable; see
`VOLCANO_BLE_SPEC.md` §6.2 for why this integration does not flash firmware. Note that the
Venty application-mode command `0x01` and the bootloader's page-data sub-command share an id
and are told apart by the device's mode and by byte 1 — one more reason not to write mask
values this document does not list.

---

## 4. Connect sequence

What the vendor app (v3.5.1) does after `startNotifications()` on the control
characteristic (CONFIRMED, in order):

1. read GAP device name → serial (optional)
2. `0x02` firmware info (with response)
3. `0x1D` advertising info
4. `0x01` status
5. `0x04` usage counters
6. `0x03` analysis, then `0x23` key id — both always, in application and bootloader alike
7. `0x05` serial and colour; the app waits up to a second for the signing key id (§3.7) and
   the serial, then asks the vendor's server for the current firmware
8. `0x06` brightness / vibration / boost timeout (7 bytes)
9. `[0x01, 0x06]` connection interval (`0x30` prefix in the bootloader)
10. every 500 ms: `0x01`; every 31st tick `0x04` instead

Up to v3.4.1 step 6 was `0x23` alone (`0x03` in the bootloader), sent after the server
request rather than before it.

storz-rs, verified on a real Venty, gets away with just steps 2, 3, 4, 5 — so the minimum a
client needs is `0x02, 0x1D, 0x01, 0x04` (STRONG). Whether `0x1D` is required at all is
SPECULATIVE. A client should skip 6 and 9.

---

## 5. Model differences and limits

| | Venty | Veazy |
|---|---|---|
| Name prefix | `S&B VY` | `S&B VZ` |
| Boost visualisation bit | direct | **inverted** |
| Permanent Bluetooth | read; write from firmware V01.12 | read + write |
| Find device (`0x0D`) | firmware V01.12 and newer | always |
| Boost timeout toggle | firmware minor ≥ 8 | always |
| Colour index (`0x05` byte 18) | ignored | decoded |

Limits used by the app (CONFIRMED): target 40–210 °C, boost and superboost offsets 1–99 °C,
brightness 1–9. In boost mode the reported target **already is** the effective one, `base
target + boost`, and in superboost `base target + boost + superboost` (seen on a Venty and a
Veazy, §2.5): do not add the offsets again. This differs from reactive-volcano-app, which adds
the boost; the vendor app's own arithmetic is inconsistent. Whether superboost adds the same when
it is not entered from a boost is not seen. The integration shows the base target: it subtracts
the boost in boost mode, and holds the last known target in superboost and at the 210 °C limit.
Only when it has none, connecting during a superboost, does it subtract both offsets. It sends an unconfirmed
target again only after the boost.

---

## 6. What a client should read, and when

| On connect | Poll while connected | Derived |
|---|---|---|
| `0x02`, `0x05`, `0x04`, `0x06`, `0x1D` | `0x01` every 500 ms–2 s; `0x04` and `0x06` occasionally (the app: `0x04` every ~15 s) | heater on = mode ≠ 0; ready = settings bit 1; charging = byte 13 > 0; effective target per §5 |

Because every `0x01` reply carries the full state, a *pending write* is confirmed by the
very next poll reply — there is no per-value notification to race against (contrast
`VOLCANO_BLE_SPEC.md` §5). The rule about never replaying an "on" command against a device
that has since gone off still applies; so does treating bootloader mode (§3.1) as
"do not control".

---

## 7. Unknowns, and how to settle them

1. Whether the device notifies `0x01` on its own (§1.2). Connect, send the init sequence, stop
   polling, change the temperature on the device: does a frame arrive?
2. Mask `0x10` (auto-off countdown write) and heater modes `2`/`3` over BLE (§2.2).
3. Whether superboost adds both offsets when it is not entered from a boost (§2.5).
4. Frame bytes 12, 18, 19 and settings bit 7 of `0x01`, and 8–10 of `0x02`.
5. What a target written during a boost sets, the base or the effective one: do it, then
   download the diagnostics within five minutes. `frames.status_history` in it
   holds every changed `0x01` frame, raw, with how many seconds before the download it was
   first seen.
6. Whether the advertisement carries manufacturer id `1736` (§1) — decides whether a
   Bluetooth matcher can use it.

---

## 8. Sources

- **Vendor web app** — `js/qvap.js` and `js/main.js` from `https://app.storz-bickel.com/`,
  version 3.4.1 (fetched 2026-08-28), re-checked against version 3.5.1 (fetched 2026-12-16). Ground truth for every CONFIRMED row; the bit names
  (`BIT_SETTINGS_*`, `maskSetTemperatureWrite`, …) are the app's own.
- **[storz-rs](https://github.com/flakesonnix/storz-rs)** (`src/protocol/venty.rs`) — Rust
  library, **verified on a real Venty** by its author; source of the STRONG rows about the
  minimal init sequence and write-without-response. Disagrees with the vendor app on the
  `0x02` decode, the current-temperature bytes and the meaning of settings bit 6 and `0x06`
  byte 6; the vendor app wins on each.
- **[reactive-volcano-app](https://github.com/firsttris/reactive-volcano-app)**
  (`src/hooks/venty-veazy/*`) — TypeScript web app storz-rs was derived from; same
  agreements and disagreements.
- **[lorek123/ha-snb#8](https://github.com/lorek123/ha-snb/issues/8)** — a Venty owner's log
  (V01.11); original source of the `0x8000` in §2.4. Read through
  **[snb-ble](https://github.com/lorek123/snb-ble)** 0.1.25, whose tests and changelog record
  the frame; the log itself was not checked.
