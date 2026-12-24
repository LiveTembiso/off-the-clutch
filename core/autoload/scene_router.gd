extends Node
## One place for moving between screens and drives, so loading and fades stay consistent.

signal scene_changed(path: String)


func go_to(path: String) -> void:
	var error := get_tree().change_scene_to_file(path)
	if error != OK:
		push_error("SceneRouter: could not open %s (error %d)" % [path, error])
		return
	scene_changed.emit(path)
