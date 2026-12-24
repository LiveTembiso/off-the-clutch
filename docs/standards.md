# Standards

## Files and names

- Files and folders: `snake_case`. Scenes and their script share a name: `hatchback.tscn`, `hatchback.gd`.
- Nodes and classes: `PascalCase`. Functions, variables, signals: `snake_case`. Constants and enum values: `UPPER_SNAKE_CASE`.
- Organise by feature, not by file type. A vehicle's model, scene, script and spec sit in the same folder.
- Commit `*.import` and `*.uid` files. Never commit `.godot/`.

## GDScript

- Static typing everywhere: variables, parameters and return types. Untyped declarations raise a warning.
- Script order: `class_name`, `extends`, doc comment, signals, enums, constants, `@export` vars, public vars,
  private vars (`_name`), `@onready` vars, built-in callbacks, public methods, private methods.
- Format with `gdformat --line-length 110`; lint with `gdlint`. Tabs for indentation.
- Signals are past tense (`money_changed`). Call down, signal up: parents call children; children emit signals.
- Get nodes with `%UniqueName` or `@export var node: Node`, not long `$Path/To/Node` strings.
- No magic numbers in gameplay code. Tunable values are `@export` vars or live in a `Resource`.

## Scenes

- Small scenes that do one thing, composed into bigger ones. A scene must run on its own (F6) where possible.
- Game data is a typed `Resource` (`.tres`): vehicle specs, routes, jobs, lessons. Logic reads data; it does not hard-code it.
- Autoloads are only for true global services. Today: `InputSetup`, `Settings`, `GameState`, `SceneRouter`.
- Change scenes through `SceneRouter.go_to()`.

## World conventions

- 1 unit = 1 metre. Y up. Vehicles face -Z.
- Drive on the left. Lane width 3.0 to 3.5 m. Kerb height 0.15 m.
- Speeds are stored in metres per second and shown in km/h.

## Physics

- Jolt Physics, 60 ticks a second, physics interpolation on.
- Movement goes in `_physics_process`; visuals and UI in `_process`.
- Collision shapes are simple (boxes, capsules, convex hulls). Never use a render mesh as a moving body's collider.

## Two renderers, one project

- Apps use the Mobile renderer. The web build uses Compatibility (WebGL 2).
- Lighting is baked with `LightmapGI`; real-time lights are kept to the sun and vehicle lamps.
- Test anything visual in both renderers before calling it done.

## Git

- Small commits with a clear subject line in the imperative: "Add hatchback wheel colliders".
- `main` always passes CI. Work on a branch and open a pull request for anything beyond a tiny fix.
