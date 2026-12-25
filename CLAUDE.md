# Working in this repository

Off the Clutch is a Godot 4.8 game (GDScript) for web, Android and iOS from one project.
Target devices: mid-range to high-end phones and computers.

## Before you finish any change

Run all four and fix what they report:

```sh
godot --headless --import
godot --headless --script res://tests/run_checks.gd
godot --headless --script res://tests/test_street.gd
gdformat --check --line-length 110 $(git ls-files '*.gd' ':!.claude') && gdlint $(git ls-files '*.gd' ':!.claude')
```

## Rules

- Follow `docs/standards.md` and `docs/asset_pipeline.md`. Read them before adding code or assets.
- Check engine APIs against the installed engine, not memory: `godot --headless --doctool <dir>` writes the
  class reference for the exact version in use.
- Everything must work in both renderers: Mobile (apps) and Compatibility (web). Do not use a feature
  that only one of them supports without a fallback.
- Vehicles are built from their `VehicleSpec` (real metres and kilograms). Never eyeball proportions.
- Vehicle proportions must be real even though the look is stylised: each vehicle is matched to a real
  reference vehicle in `docs/vehicle_proportions.md`, cabin included. Proportions first, detail after.
- Every asset that goes into the game is made with the matching skill in `.claude/skills/`, loaded before
  the work starts: vehicles with `vehicle` (never a quick hand-written builder); people with
  `blender-sculpting`, `blender-character-rigging`, `blender-clothing` and `blender-animation`; trees, terrain
  and building kits with `blender-environment-kits` and `blender-hardsurface-modeling`; materials with
  `blender-pbr-materials`; renders and lighting with `blender-rendering` and `blender-lighting-lookdev`;
  in-game lighting with `godot-3d-essentials`. Check every asset with `blender-asset-qa` before export.
- One unit is one metre. Y is up. Vehicles face -Z.
- Road markings and traffic signals follow `docs/road_rules.md` (taken from the official SARTSM manual).
  Never draw a marking or place a signal from memory; read the numbers from `tools/road_rules.py`.
- South African roads: drive on the left, right-hand-drive cars, speeds in km/h, K53 rules.
- Text shown to players is plain South African English. Product decisions live in the claude.ai
  project doc "off-the-clutch-scope"; the screen designs live in the "Off the Clutch game design" canvas.
- Never commit export credentials, keystores or signing files.
- `.claude/skills/` holds third-party agent skills (sources and licences in
  `.claude/skills/THIRD_PARTY.md`). They are reference material; where one disagrees with this file or
  `docs/`, this repository's rules win. Their scripts are not part of the game and are not linted.
