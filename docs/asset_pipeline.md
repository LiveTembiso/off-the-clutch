# Asset pipeline

How models, textures and lighting are made so the game is crisp on mid-range and better phones,
and still runs in a browser.

## Source and export

- Author in Blender. Keep `.blend` files in `source_assets/`. Export `.glb` (glTF binary) into the feature folder.
- Apply scale and rotation before export. 1 Blender unit = 1 metre. Origin at ground level, centred.
- Name objects in `PascalCase`; suffix collision meshes `-colonly` or `-convcolonly` so Godot builds colliders.
- One material per surface type, shared across models where possible.

## Vehicles

- Build to the `VehicleSpec`: length, width, height, wheelbase, track and wheel radius must match within 2 cm.
- Separate objects: `Body`, `WheelFL`, `WheelFR`, `WheelRL`, `WheelRR`, `SteeringWheel`, `Glass`, `Interior`,
  and one object per lamp group.
- Lamps, as on a real car:
  - Rear, visible from directly behind: tail lamps, brake lamps, indicators (amber), reverse lamps (white),
    number-plate light, high-mounted brake lamp.
  - Front, visible from directly ahead: headlamps, indicators (amber), daytime lights.
  - Side repeaters on the mirrors or front wings.
  - Each lamp group has its own emissive material so code can switch it on and off.
- Right-hand drive. Number plates use the Western Cape format.

## Every asset is made with its skill

Load the matching skill from `.claude/skills/` before starting (the list is in `CLAUDE.md`).

Vehicles go through the `vehicle` skill, one run folder per vehicle in `runs/<id>/`:
`spec.json` (published dimensions), `curves.json` (body lines), `parts.json` (arches, glass, lamps, doors,
cabin), `checks/` (camera solve, door swing, crush, score against each reference photo) and `ops/` for
anything the skill has no part type for (for the taxi: livery and passenger benches).
Reference photos stay outside the repository; the run records only numbers measured from them.
The gate is the skill's: silhouette match of 0.90 or better against every reference photo, and the door
and crush checks passing. The skill's output is a detailed source model (hundreds of thousands of
triangles); the game copy must be reduced to the budgets below with `blender-game-optimization` first.
`tools/build_vehicles.py` is the old quick builder: its models are placeholders until each vehicle has
had its own skill run.

## Detail budgets (per item, highest quality level)

| Item | Triangles | Textures |
|---|---|---|
| Player vehicle, outside | up to 60 000 | 2048 px |
| Player vehicle, cockpit | up to 40 000 | 2048 px |
| Traffic vehicle | up to 15 000 | 1024 px |
| Building | up to 8 000 | 1024 px, shared atlas |
| Street prop (sign, light, bin) | up to 1 500 | shared atlas |
| Pedestrian | up to 8 000 | 1024 px |

- Every model that can be far from the camera gets automatic levels of detail on import.
- The web build uses the Medium level and half-size textures.

## Textures

- PNG or JPEG sources; Godot compresses on import (ETC2/ASTC for phones is switched on in the project).
- Base colour, normal and one packed map (occlusion, roughness, metallic) per material.
- Texel density: about 512 px per metre on the player vehicle, 128 to 256 px per metre on the world.
- Text that players must read (signs, plates, road paint) is modelled or uses its own sharp texture, never a blurry atlas corner.

## Lighting

- Static world lighting is baked with `LightmapGI`. Models need a second UV set; enable lightmap UV generation on import.
- One sun, one sky. Night, rain and fog are separate baked sets plus weather effects.

## Streets

- Real street layout comes from OpenStreetMap (credit "© OpenStreetMap contributors" in the game).
- `tools/` holds the import script that turns street data into road meshes, kerbs, lane markings and sign positions.
- Route data (turns, stops, checks, speed limits) lives in `data/routes/` as resources.

## Checks before an asset is accepted

1. Imports with no errors or warnings.
2. Dimensions match the spec or the real object.
3. Looks right in both renderers, at Low and High quality.
4. Within the triangle and texture budget.

## Tools that build the assets

Models made so far are built by scripts, so they can be rebuilt and reviewed line by line.
They need `pip install bpy shapely mapbox_earcut opencv-python numpy`.

| Script | Makes |
|---|---|
| `tools/import_street.py` | `source_assets/osm/somerset_road.json` and `data/routes/somerset_road.tres` from the OpenStreetMap extract |
| `tools/make_textures.py` | road, brick paving, coloured facades, leaves, the mountain backdrop and signs in `source_assets/textures/` |
| `tools/build_street.py` | `world/cape_town/streets/somerset_road/somerset_road.glb` |
| `tools/build_vehicles.py` | every `vehicles/<name>/<name>.glb` (proportion models for all six), including `vehicles/hatchback/hatchback.glb` and the lighter `hatchback_traffic.glb`, from `hatchback_spec.tres` |

The `.blend` files these scripts save into `source_assets/blender/` are not committed; run the script to get one.
Hand-made `.blend` files are committed as usual.

Road paint in `tools/build_street.py` and signal posts in the street scene are placed from `docs/road_rules.md`.
Where the map has no building beside the main road, the builder fills the gap with an invented one so the
street has a continuous wall; those are named `infill…` in the script and are not real buildings.

Known gaps in the one-street test, to close in later steps: the ground is flat, lighting is not baked yet,
building heights and colours are guessed where OpenStreetMap has none, the mountain is a painted backdrop,
and the hatchback has dark windows and no cockpit.
