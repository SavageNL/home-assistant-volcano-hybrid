# Dashboards

Paste these into a dashboard's raw configuration editor (or a card's YAML editor). The entity ids assume the default device name, `volcano_hybrid`; adjust them if your device got another name.

All three examples are live: they are Home Assistant's own cards running in
your browser against a made-up Volcano Hybrid, so you can turn the heater and
pump on and off or drag the target temperature. Nothing here talks to a real
device.

<div class="ha-demo-states">
<ha-embed-provider id="volcano">
<script type="text/yaml">
--8<-- "demo/volcano_hybrid.yaml"
</script>
</ha-embed-provider>
</div>

## Complete dashboard using only stock cards

A single dashboard that brings together temperature control, preset temperature
buttons, a status card, and the device settings, using only built-in Home
Assistant cards (no `custom:button-card` or other HACS frontend cards). It is a
[Sections](https://www.home-assistant.io/dashboards/sections/) view, so it
reflows to one column on a phone and up to two on a wider screen.

Create a new dashboard (Settings > Dashboards > Add dashboard > New dashboard
from scratch), open its three-dot menu > Raw configuration editor, and paste the
whole block below.

The entity ids assume the default device slug `volcano_hybrid`; adjust them if
you renamed the device. Most of the Volcano's entities are disabled by default
(the settings, the diagnostics, and the PRV error sensors), so the Control and
Presets sections work right away, while the Status and Settings sections show a
reminder to enable those entities first (Settings > Devices & services > Volcano
Hybrid > the entity > gear icon > Enabled).

The live version below leaves out the Status section's message (All good / Not
connected / PRV error): it is a template, and the demo cannot render templates.

<div class="ha-demo">
<ha-embed-dashboard provider="volcano" style="height: 1100px">
<script type="text/yaml">
--8<-- "dashboards/complete.yaml:demo-before-status-message"
--8<-- "dashboards/complete.yaml:demo-after-status-message"
</script>
</ha-embed-dashboard>
</div>

```yaml
--8<-- "dashboards/complete.yaml"
```

## Grid with shut-off timer and current states

An example grid with a header and a thermostat entity (both standard Home Assistant components).

<div class="ha-demo">
<ha-embed-section provider="volcano">
<script type="text/yaml">
--8<-- "dashboards/grid.yaml"
</script>
</ha-embed-section>
</div>

```yaml
--8<-- "dashboards/grid.yaml"
```

## Preset temperature buttons

One full-width button per temperature: each sets the Volcano to that temperature and switches the
heater on, using Home Assistant's own button card. Tap one in the demo, and the
thermostat above shows the new target. Change the names and temperatures to
the ones you use.

<div class="ha-demo">
<ha-embed-section provider="volcano">
<script type="text/yaml">
--8<-- "dashboards/presets.yaml"
</script>
</ha-embed-section>
</div>

```yaml
--8<-- "dashboards/presets.yaml"
```
