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
