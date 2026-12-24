# Off the Clutch

A driving game set in Cape Town. Learn on real K53 test routes, then earn a living as a driver.
Built with **Godot 4.8** from one project for the web, Android and iOS.

## Run it

1. Install [Godot 4.8 (standard build)](https://godotengine.org/download).
2. Open this folder in Godot: **Import**, pick `project.godot`.
3. Press **F5**. It opens the one-street test: Somerset Road in Green Point.
   Arrow keys or W A S D to drive, Z and C to indicate. Hold brake at a standstill to reverse.

Street layout © OpenStreetMap contributors.

## Check it

```sh
godot --headless --import
godot --headless --script res://tests/run_checks.gd
godot --headless --script res://tests/test_street.gd
pip install "gdtoolkit==4.*" && gdformat --check --line-length 110 $(git ls-files '*.gd' ':!.claude') && gdlint $(git ls-files '*.gd' ':!.claude')
```

The same steps run on every push (`.github/workflows/ci.yml`).

## Where things live

| Folder | What goes in it |
|---|---|
| `core/` | Start-up scene and the always-loaded services: settings, game state, input, scene changes |
| `vehicles/` | One folder per vehicle (model, scene, spec), plus `common/` for shared vehicle code |
| `world/` | Cape Town streets and buildings, test yards, shared signs, road markings, traffic lights, weather |
| `traffic/` | Other road users: cars, taxis, buses, pedestrians |
| `rules/` | K53 marking: checks, penalties, licence points |
| `modes/` | `learn/` (lessons, test routes, yard, mock test) and `drive/` (jobs, career, garage) |
| `player/` | Cameras and controls (touch, keyboard, tilt) |
| `ui/` | Theme, reusable components, the driving HUD, and one folder per screen |
| `audio/` | Music, sound effects, instructor voice |
| `data/` | Routes, jobs and lessons as data files |
| `tests/` | Headless checks |
| `source_assets/` | Blender files and raw textures. Godot ignores this folder |
| `tools/` | Scripts that prepare data, such as street import. Godot ignores this folder |
| `docs/` | Standards, asset pipeline, roadmap |

## Read next

- `docs/standards.md`: how code, scenes and files are written here
- `docs/asset_pipeline.md`: how models, textures and lighting are made and checked
- `docs/roadmap.md`: build order
