# Third-party agent skills

These folders hold agent skills written by other people. They were copied in on 2026-12-24 after
a review of their instructions and scripts. Each folder keeps its own licence file.
They are reference material for the assistant working on this repository; they are not part of
the game and are not exported with it. The repository's own rules (`CLAUDE.md`, `docs/standards.md`,
`docs/asset_pipeline.md`) win wherever a skill says something different.

| Folders | Source | Commit | Licence |
|---|---|---|---|
| `godot-gdscript`, `godot-gdscript-headless-testing`, `godot-3d-essentials`, `godot-physics`, `godot-nodes-scenes`, `godot-resources`, `godot-signals-groups`, `godot-ui-control`, `godot-export`, `godot-audio`, `godot-shaders` | github.com/gamedev-skills/awesome-gamedev-agent-skills (`skills/godot/`) | 2edd54a | Apache 2.0 (see `LICENSE` and `NOTICE` in each folder) |
| `blender-core`, `blender-hardsurface-modeling`, `blender-retopology-uv`, `blender-pbr-materials`, `blender-texture-baking`, `blender-game-optimization`, `blender-export-pipelines`, `blender-asset-qa` | github.com/EL4CTEO/blender-skills (`skills/`) | 04fbfe6 | MIT |
| `godot` | github.com/bfollington/terma (`plugins/tsal/skills/godot`) | 70a0ff4 | CC BY-SA 4.0 |
| `vehicle` | github.com/duolahypercho/zstack (`skills/vehicle`) | 74f7786 | MIT |

## Changes made to the copies

- `godot/SKILL.md` (CC BY-SA 4.0, modified): removed one paragraph that advised running Godot
  with the agent's sandbox switched off, and renamed the heading above it to match.
- `blender-*`: the `agents/openai.yaml` files were left out. Nothing else was changed.
- Everything else is unmodified.

## Left out on purpose

- From the game-dev collection: C#, tile maps, 2D movement, multiplayer and animation skills, and
  the skills for other engines. This game does not use them.
- From the Blender collection: sculpting, characters, hair, clothing, video, weather and the other
  skills this game does not need yet.
- From terma: `godot-interactive`, which wires a live bridge into the Godot editor.

## Known limits

- The Blender and vehicle skills need Blender 5.2 or newer. The vehicle critique scripts also need
  numpy, opencv-python and scipy.
- The vehicle skill's first choice for reference views is an image generation tool. Where there is
  none, use its web-photo route, and keep reference photos out of this repository.
- `godot/SKILL.md` is older than the others in places: it suggests `--check-only` (which fails on
  scripts that use autoloads) and `load_steps` in resource headers (no longer written since 4.6).
  Follow `godot-gdscript` and `godot-resources` on those points.
