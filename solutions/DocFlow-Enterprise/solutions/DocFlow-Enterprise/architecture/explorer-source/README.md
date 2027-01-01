# DocFlow architecture explorer

[Launch the explorer](https://aws.bysrkn.com/solutions/DocFlow-Enterprise/architecture/) · [Read the case study](../../README.md)

## Open and explore

Open `../index.html` in a modern browser. The standalone HTML includes all artwork, styles, data and scripts; the explorer itself has no runtime dependency on AWS, the network or a third-party library. Official AWS documentation links require internet access only when followed.

- The default desktop view fits the diagram into the available viewport without an open drawer. On a small display, the existing AITS behavior prioritizes readable zoom; press **Fit** for the full diagram.
- **About** opens an optional project overview, purpose, architecture and usage explanation. The main diagram remains available.
- Choose **Overview**, **Document Processing**, **Identity & Security**, or **Reliability & Operations**.
- Click any service card, or focus it with Tab and press Enter/Space. The selected card and related components highlight; unrelated nodes dim. The right-side drawer provides an educational overview of the service, its specific purpose in DocFlow, deployment configuration, a numbered explanation of how it works, and security where relevant. AWS service titles and names in the explanations link directly to official AWS documentation in a new tab. Press Escape or × to close. Related-component buttons remain in the explorer and can jump to another view.
- The footer legend distinguishes request (blue), data (green), workflow (orange), operations (purple), and security (dashed red). Dots animate direct event/data/telemetry paths when focused; dashed policy relationships do not imply packet traffic. Pause motion is available when such paths are selected; reduced-motion preference is respected.
- Dark navy is the initial theme; light mode is selectable. The shared AITS theme preference is retained where local browser storage is available.
- Use zoom, pan, Fit or full screen. On narrow screens the drawer overlays the canvas and the navigation can scroll.

## Source and checks

- `source/content.py` — authoritative editable component descriptions and official AWS documentation destinations.
- `source/build.py` — authoritative node/edge layout and model assembler.
- `diagram-data.json` — generated, readable metadata with routes and introductory content.
- `source/styles.css`, `source/app.js`, `source/template.html` — AITS interface source adapted for DocFlow.
- `assets/icons` — project-supplied AWS architecture artwork and provenance manifest; employee light/dark variants retained from CloudOps Enterprise.
- `assets/logo.png` — original CloudOps Enterprise AITS logo.

[Rebuild and test the explorer](../../docs/VALIDATION.md#interactive-architecture)
