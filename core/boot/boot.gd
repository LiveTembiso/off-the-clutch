extends Control
## First scene. Shows the game name and build details until the real opening screen exists.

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
