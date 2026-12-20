---
template: home.html
title: Volcano Hybrid for Home Assistant
hide:
  - navigation
  - toc
---

<!--
The landing page. Its copy and layout are in overrides/home.html; this file is
only the live demo, rendered inside the browser frame of the "Live demo"
section. It is the complete dashboard from dashboards.md, pulled from the same
YAML file, so the demo here and the YAML users copy there cannot drift apart.
-->

<div class="ha-demo-states">
<ha-embed-provider id="volcano" color-scheme="dark" data-fixed-color-scheme>
<script type="text/yaml">
--8<-- "demo/volcano_hybrid.yaml"
</script>
</ha-embed-provider>
</div>

<div class="ha-demo">
<ha-embed-dashboard provider="volcano" style="height: 1100px">
<script type="text/yaml">
--8<-- "dashboards/complete.yaml:demo-before-status-message"
--8<-- "dashboards/complete.yaml:demo-after-status-message"
</script>
</ha-embed-dashboard>
</div>
