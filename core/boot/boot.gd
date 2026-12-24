extends Control
## First scene. Shows the game name and build details until the real opening screen exists.

## Until the menus exist, the game goes straight from this screen to the one-street test.
@export_file("*.tscn")
var next_scene: String = "res://world/cape_town/streets/somerset_road/somerset_road_street.tscn"
@export_range(0.0, 5.0, 0.1) var hold_s: float = 1.0

@onready var _details: Label = %Details


func _ready() -> void:
	var version: String = ProjectSettings.get_setting("application/config/version", "0.0.0")
	var renderer: String = RenderingServer.get_current_rendering_method()
	_details.text = (
		"Version %s · Godot %s · %s renderer"
		% [
			version,
			Engine.get_version_info().string,
			renderer,
		]
	)
	if not next_scene.is_empty():
		await get_tree().create_timer(hold_s).timeout
		SceneRouter.go_to(next_scene)
