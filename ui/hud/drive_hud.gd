class_name DriveHud
extends CanvasLayer
## The on-screen display while driving: speed, the limit, indicators, and touch controls on phones.
## Test version for the one-street milestone; the designed HUD from the canvas replaces it later.

const TOUCH_ACTIONS: Dictionary[String, StringName] = {
	"<": &"steer_left",
	">": &"steer_right",
	"Brake": &"brake",
	"Go": &"accelerate",
}

const ARROW_FROM_CENTRE_PX := 62.0
const ARROW_TOP_PX := 24.0
const ARROW_SIZE_PX := 18.0

@export var vehicle: RoadVehicle
@export var route: StreetRoute
@export var force_touch_controls: bool = false

var _speed: Label
var _left: Polygon2D
var _right: Polygon2D
var _status: Label


func _ready() -> void:
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	var street := _label(
		root, route.display_name if route else "", 15, Control.PRESET_TOP_LEFT, Vector2(16, 10)
	)
	street.modulate.a = 0.9
	_status = _label(root, "", 13, Control.PRESET_TOP_LEFT, Vector2(16, 32))
	var credit := _label(root, route.credit if route else "", 9, Control.PRESET_BOTTOM_LEFT, Vector2(16, -18))
	credit.modulate.a = 0.7

	var limit := _label(
		root,
		"%d" % int(route.speed_limit_kmh) if route else "",
		18,
		Control.PRESET_TOP_RIGHT,
		Vector2(-62, 12)
	)
	limit.custom_minimum_size = Vector2(46, 46)
	limit.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	limit.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	var sign_style := StyleBoxFlat.new()
	sign_style.bg_color = Color.WHITE
	sign_style.border_color = Color(0.85, 0.1, 0.1)
	sign_style.set_border_width_all(5)
	sign_style.set_corner_radius_all(23)
	limit.add_theme_stylebox_override(&"normal", sign_style)
	limit.add_theme_color_override(&"font_color", Color.BLACK)
	limit.remove_theme_constant_override(&"outline_size")

	_speed = _label(root, "0", 30, Control.PRESET_CENTER_TOP, Vector2(-40, 4))
	_speed.custom_minimum_size = Vector2(80, 0)
	_speed.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var unit := _label(root, "km/h", 10, Control.PRESET_CENTER_TOP, Vector2(-40, 40))
	unit.custom_minimum_size = Vector2(80, 0)
	unit.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_left = _arrow(root, -1.0)
	_right = _arrow(root, 1.0)

	if force_touch_controls or DisplayServer.is_touchscreen_available():
		_build_touch_controls(root)


func _process(_delta: float) -> void:
	if vehicle == null:
		return
	_speed.text = "%d" % int(round(vehicle.get_speed_kmh()))
	var lit := vehicle.is_blink_lit()
	var state := vehicle.indicator
	var left_on := state == RoadVehicle.Indicator.LEFT or state == RoadVehicle.Indicator.HAZARD
	var right_on := state == RoadVehicle.Indicator.RIGHT or state == RoadVehicle.Indicator.HAZARD
	_left.modulate = Color(0.2, 1.0, 0.3) if left_on and lit else Color(1, 1, 1, 0.18)
	_right.modulate = Color(0.2, 1.0, 0.3) if right_on and lit else Color(1, 1, 1, 0.18)
	_status.text = "Reverse" if vehicle.reversing else ""


func _label(parent: Control, text: String, size: int, preset: Control.LayoutPreset, offset: Vector2) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override(&"font_size", size)
	label.add_theme_color_override(&"font_outline_color", Color(0, 0, 0, 0.8))
	label.add_theme_constant_override(&"outline_size", 4)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(label)
	label.set_anchors_and_offsets_preset(preset)
	label.position += offset
	return label


## A drawn triangle, because the web build has no font with arrow symbols in it.
func _arrow(parent: Control, side: float) -> Polygon2D:
	var holder := Control.new()
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(holder)
	holder.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	holder.position += Vector2(side * ARROW_FROM_CENTRE_PX, ARROW_TOP_PX)
	var arrow := Polygon2D.new()
	var half := ARROW_SIZE_PX * 0.5
	arrow.polygon = PackedVector2Array(
		[Vector2(side * half, 0.0), Vector2(-side * half, -half), Vector2(-side * half, half)]
	)
	holder.add_child(arrow)
	return arrow


func _build_touch_controls(root: Control) -> void:
	var places: Dictionary[String, Array] = {
		"<": [Control.PRESET_BOTTOM_LEFT, Vector2(24, -96)],
		">": [Control.PRESET_BOTTOM_LEFT, Vector2(116, -96)],
		"Brake": [Control.PRESET_BOTTOM_RIGHT, Vector2(-196, -96)],
		"Go": [Control.PRESET_BOTTOM_RIGHT, Vector2(-104, -96)],
	}
	for text: String in TOUCH_ACTIONS:
		var button := Button.new()
		button.text = text
		button.custom_minimum_size = Vector2(80, 72)
		button.focus_mode = Control.FOCUS_NONE
		button.add_theme_font_size_override(&"font_size", 20)
		root.add_child(button)
		button.set_anchors_and_offsets_preset(places[text][0])
		button.position += places[text][1]
		var action := TOUCH_ACTIONS[text]
		button.button_down.connect(Input.action_press.bind(action))
		button.button_up.connect(Input.action_release.bind(action))
