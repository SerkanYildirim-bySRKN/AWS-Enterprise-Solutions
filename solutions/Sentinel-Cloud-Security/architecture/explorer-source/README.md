# Sentinel architecture explorer

[Open the interactive architecture](https://aws.bysrkn.com/solutions/Sentinel-Cloud-Security/architecture/) · [Case study](../../README.md)

Choose a view and select a component to highlight its connections. Use the details panel to follow related resources. The [overview](../diagrams/overview.png) and five specialist diagrams use the same component model.

## Rebuild and verify

From this folder, run the commands below with Python 3, Node.js and Inkscape installed.

```bash
python3 source/render.py
python3 source/test.py
node source/test-logic.cjs
```

The renderer imports the builder, which writes the standalone HTML and diagram data. The renderer also exports the six SVG and PNG views. The README animation is a separate asset. The [icon manifest](assets/icons/manifest.json) records the AWS icon sources.

The Python checks cover geometry, relationships, icons and script syntax. The Node.js harness exercises component selection, related resources, themes and navigation in a simulated document.
