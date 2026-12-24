extends SceneTree
## Headless project checks. Run with:
##   godot --headless --script res://tests/run_checks.gd
## Exits with code 1 when anything fails, so CI can block the change.

const VEHICLES_DIR := "res://vehicles"

var _failures: int = 0


func _initialize() -> void:
	_check_vehicle_specs()
	_check_main_scene()
	if _failures == 0:
		print("All checks passed.")
	quit(1 if _failures > 0 else 0)


func _fail(message: String) -> void:
	_failures += 1
	printerr("FAIL: " + message)


func _check_vehicle_specs() -> void:
	var found := 0
	for folder: String in DirAccess.get_directories_at(VEHICLES_DIR):
		var path := "%s/%s/%s_spec.tres" % [VEHICLES_DIR, folder, folder]
		if not ResourceLoader.exists(path):
			continue
		found += 1
		var spec := load(path) as VehicleSpec
		if spec == null:
			_fail("%s is not a VehicleSpec" % path)
			continue
		for problem: String in spec.get_problems():
			_fail("%s: %s" % [path, problem])
	if found == 0:
		_fail("no vehicle specs found")
	else:
		print("Checked %d vehicle specs." % found)


func _check_main_scene() -> void:
	var path: String = ProjectSettings.get_setting("application/run/main_scene", "")
	if path.is_empty() or not ResourceLoader.exists(path):
		_fail("main scene is missing: '%s'" % path)
		return
	var packed := load(path) as PackedScene
	if packed == null or not packed.can_instantiate():
		_fail("main scene cannot be instantiated: %s" % path)
