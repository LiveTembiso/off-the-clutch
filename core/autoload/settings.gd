extends Node
## Player settings, saved to user://settings.cfg.
## Mirrors the Settings screens: controls, display and sound.

signal changed(section: StringName, key: StringName)

enum Steering { ARROWS, WHEEL, TILT }
enum Driving { EASY, MANUAL }
enum Graphics { LOW, MEDIUM, HIGH }

const PATH := "user://settings.cfg"

var steering: Steering = Steering.ARROWS
var steering_sensitivity: float = 0.6
var driving: Driving = Driving.EASY
var auto_shoulder_check: bool = false
var swap_sides: bool = false
var graphics: Graphics = Graphics.MEDIUM
var use_mph: bool = false
var vibration: bool = true
var music_volume: float = 0.5
var sfx_volume: float = 0.8


func _ready() -> void:
	load_settings()


func load_settings() -> void:
	var file := ConfigFile.new()
	if file.load(PATH) != OK:
		return
	steering = file.get_value("controls", "steering", steering) as Steering
	steering_sensitivity = file.get_value("controls", "steering_sensitivity", steering_sensitivity)
	driving = file.get_value("controls", "driving", driving) as Driving
	auto_shoulder_check = file.get_value("controls", "auto_shoulder_check", auto_shoulder_check)
	swap_sides = file.get_value("controls", "swap_sides", swap_sides)
	graphics = file.get_value("display", "graphics", graphics) as Graphics
	use_mph = file.get_value("display", "use_mph", use_mph)
	vibration = file.get_value("display", "vibration", vibration)
	music_volume = file.get_value("sound", "music_volume", music_volume)
	sfx_volume = file.get_value("sound", "sfx_volume", sfx_volume)


func save_settings() -> void:
	var file := ConfigFile.new()
	file.set_value("controls", "steering", steering)
	file.set_value("controls", "steering_sensitivity", steering_sensitivity)
	file.set_value("controls", "driving", driving)
	file.set_value("controls", "auto_shoulder_check", auto_shoulder_check)
	file.set_value("controls", "swap_sides", swap_sides)
	file.set_value("display", "graphics", graphics)
	file.set_value("display", "use_mph", use_mph)
	file.set_value("display", "vibration", vibration)
	file.set_value("sound", "music_volume", music_volume)
	file.set_value("sound", "sfx_volume", sfx_volume)
	file.save(PATH)


## Call after changing a value so listeners (HUD, audio, renderer) can react.
func notify_changed(section: StringName, key: StringName) -> void:
	save_settings()
	changed.emit(section, key)
