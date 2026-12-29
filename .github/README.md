# Storz & Bickel for Home Assistant

[![Validate][validate_badge]][validate_url]
[![gh_latest_release_badge]][gh_latest_release_url]
![gh_release_date_badge]
[![gh_issues_badge]][gh_issues_url]

A Home Assistant integration for the Storz & Bickel Volcano Hybrid, Crafty / Crafty+, Venty and Veazy, over Bluetooth. Each device becomes a climate entity, with sensors for readiness, battery and faults.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../resources/climate_entity_dark.png">
  <img alt="The Volcano Hybrid as a climate entity, heating to 185 °C" src="../resources/climate_entity_light.png" width="420">
</picture>

**[See the website](https://savagenl.github.io/home-assistant-volcano-hybrid/)** for a live demo, ready-made dashboards, scripts and automations. The **[user guide](../README.md)** lists every entity and covers connecting and troubleshooting; it is also what the Home Assistant Marketplace shows.

> [!WARNING]
> Do not leave the device unattended while using this integration. Turn-off commands are retried, turn-on commands are not, and a lost Bluetooth connection means losing control until it reconnects.

## Installing

Install it from the Home Assistant Marketplace:

[![Open the repository in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SavageNL&repository=home-assistant-volcano-hybrid&category=integration)

Or download the latest release and put `custom_components/volcano_hybrid` in your `config/custom_components` folder.

## Supported devices

| Device | Tested on hardware | Notes |
| --- | --- | --- |
| Volcano Hybrid | yes | — |
| Crafty+ | yes | every reading and control confirmed (firmware V03.25) |
| Crafty | **no** | monitor-only below firmware V02.51 |
| Venty | partly | reading and setting the target temperature confirmed, other controls untested; no current temperature reported (firmware V01.11 and V01.13); polled every second while connected |
| Veazy | partly | reading and setting the target temperature confirmed, other controls untested; no current temperature reported (firmware V01.03); polled every second while connected |

## Help wanted

- **Own a Crafty, Venty or Veazy?** [Open an issue](https://github.com/SavageNL/home-assistant-volcano-hybrid/issues/new/choose) with the device's diagnostics download (on its device page in Home Assistant). That is how a device becomes tested.
- **Found a bug?** The issue templates ask for what is needed to reproduce it.
- **Want to change code?** See [CONTRIBUTING.md](../CONTRIBUTING.md). In short: `scripts/setup` once, then `scripts/test` and `scripts/lint` before a pull request.

## How the devices are controlled

The Bluetooth protocols are written down, with how sure we are of each part:

- [VOLCANO_BLE_SPEC.md](../VOLCANO_BLE_SPEC.md): every service and characteristic, the status register bits, and the firmware-update protocol (which this integration deliberately does not implement).
- [CRAFTY_BLE_SPEC.md](../CRAFTY_BLE_SPEC.md)
- [VENTY_BLE_SPEC.md](../VENTY_BLE_SPEC.md), which also covers the Veazy.

The examples website is built from `docs/` and `examples/` with MkDocs; see `mkdocs.yml`.

[validate_url]: https://github.com/SavageNL/home-assistant-volcano-hybrid/actions/workflows/validate.yml
[validate_badge]: https://github.com/SavageNL/home-assistant-volcano-hybrid/actions/workflows/validate.yml/badge.svg
[gh_latest_release_badge]: https://img.shields.io/github/v/release/SavageNL/home-assistant-volcano-hybrid
[gh_latest_release_url]: https://github.com/SavageNL/home-assistant-volcano-hybrid/releases
[gh_release_date_badge]: https://img.shields.io/github/release-date/SavageNL/home-assistant-volcano-hybrid
[gh_issues_badge]: https://img.shields.io/github/issues/SavageNL/home-assistant-volcano-hybrid
[gh_issues_url]: https://github.com/SavageNL/home-assistant-volcano-hybrid/issues
