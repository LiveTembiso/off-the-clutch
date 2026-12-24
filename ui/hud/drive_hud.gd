class_name DriveHud
extends CanvasLayer
## The driving screen from the design canvas ("Test route"): pause, direction banner, rear-view mirror,
## mistakes, look buttons, steering wheel, indicators, speed, gears and pedals.
## Easy mode only so far: the clutch and gear buttons are drawn but do nothing yet.

const PANEL := Color(0.051, 0.067, 0.09, 0.8)
const PANEL_EDGE := Color(1, 1, 1, 0.16)
const INK := Color(0.067, 0.086, 0.114)
const GREEN_SIGN := Color(0.039, 0.42, 0.255)
const INDICATOR_ON := Color(0.184, 0.82, 0.435)
const INDICATOR_ON_FILL := Color(0.059, 0.165, 0.11)
const MUTED := Color(0.667, 0.698, 0.733)
const KEY := Color(0.204, 0.235, 0.275)
const PEDALS: Dictionary[String, Array] = {
	"Clutch": [Color(0.169, 0.192, 0.22), Color(0.361, 0.396, 0.439), 96.0, &"clutch"],
	"Brake": [Color(0.486, 0.114, 0.102), Color(0.788, 0.376, 0.357), 96.0, &"brake"],
	"Go": [Color(0.039, 0.361, 0.224), Color(0.31, 0.694, 0.518), 118.0, &"accelerate"],
}
const SIDE_MARGIN := 48.0
const MIRROR_SIZE := Vector2(200.0, 55.0)
const MIRROR_BACK_M := 2.25
const MIRROR_UP_M := 1.2
const WHEEL_PX := 152.0
const GEAR_FLASH_S := 0.9
const CLUTCH_PRESSED_SCALE := 0.9
const ARROW_AHEAD: Array[Vector2] = [
	Vector2(15, 2),
	Vector2(28, 16),
	Vector2(19, 16),
	Vector2(19, 32),
	Vector2(11, 32),
	Vector2(11, 16),
	Vector2(2, 16)
]
const ARROW_LEFT: Array[Vector2] = [
	Vector2(2, 12),
	Vector2(14, 2),
	Vector2(14, 8),
	Vector2(26, 8),
	Vector2(26, 32),
	Vector2(18, 32),
	Vector2(18, 16),
	Vector2(14, 16),
	Vector2(14, 22)
]

@export var vehicle: RoadVehicle
@export var route: StreetRoute
@export var body_font: Font = preload("res://ui/theme/fonts/Barlow-SemiBold.ttf")
@export var bold_font: Font = preload("res://ui/theme/fonts/Barlow-Bold.ttf")
@export var number_font: Font = preload("res://ui/theme/fonts/BarlowCondensed-Bold.ttf")
@export var wheel_texture: Texture2D = preload("res://ui/hud/steering_wheel.png")
@export var instruction: String = "Straight on"
## When set, the banner announces this drive's turn as it comes up.
@export var planned_drive: StreetRoute
@export_range(30.0, 300.0, 10.0) var announce_turn_m: float = 120.0

var _root: Control
var _speed: Label
var _gear: Label
var _wheel: SteeringWheelControl
var _indicator_buttons: Dictionary[RoadVehicle.Indicator, Button] = {}
var _mirror_camera: Camera3D
var _banner_top: Label
var _banner_name: Label
var _banner_arrow: Polygon2D
var _clutch: Button
var _gear_flash_s: float = 0.0
var _shown_gear: String = ""


func _ready() -> void:
	_root = Control.new()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_build_top()
	_build_left()
	_build_right()


func _process(delta: float) -> void:
	if vehicle == null:
		return
	_speed.text = "%d" % int(round(vehicle.get_speed_kmh()))
	var gear_now := "R" if vehicle.reversing else str(vehicle.gear)
	if gear_now != _shown_gear:
		_shown_gear = gear_now
		_gear_flash_s = GEAR_FLASH_S
	_gear_flash_s = maxf(0.0, _gear_flash_s - delta)
	_gear.text = gear_now
	_gear.add_theme_color_override(&"font_color", INDICATOR_ON if _gear_flash_s > 0.0 else Color.WHITE)
	# In Easy mode the car works the clutch itself; show the pedal going down for each gear change.
	_clutch.modulate = Color(0.55, 0.9, 0.7) if vehicle.is_changing_gear() else Color.WHITE
	_clutch.pivot_offset = Vector2(_clutch.size.x * 0.5, _clutch.size.y)
	_clutch.scale = Vector2(1.0, CLUTCH_PRESSED_SCALE if vehicle.is_changing_gear() else 1.0)
	_update_banner()
	_wheel.shown_steer = vehicle.steering / deg_to_rad(vehicle.max_steer_deg)
	var lit := vehicle.is_blink_lit()
	for side: RoadVehicle.Indicator in _indicator_buttons:
		var on := vehicle.indicator == side or vehicle.indicator == RoadVehicle.Indicator.HAZARD
		_style_indicator(_indicator_buttons[side], on, on and lit)
	var back := vehicle.global_transform.basis.z
	var eye := vehicle.global_position + back * MIRROR_BACK_M + Vector3.UP * MIRROR_UP_M
	_mirror_camera.look_at_from_position(eye, eye + back, Vector3.UP)


func _build_top() -> void:
	var pause := _button("", Vector2(46, 46), _box(PANEL, 12, PANEL_EDGE, 1))
	_place(pause, Control.PRESET_TOP_LEFT, Vector2(SIDE_MARGIN, 18))
	for x: float in [15.0, 27.0]:
		var bar := ColorRect.new()
		bar.color = Color.WHITE
		bar.size = Vector2(4, 18)
		bar.position = Vector2(x, 14)
		bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
		pause.add_child(bar)
	pause.pressed.connect(func() -> void: Input.action_press(&"pause"))

	var banner := PanelContainer.new()
	var sign_box := _box(GREEN_SIGN, 9, Color.WHITE, 2)
	sign_box.set_expand_margin_all(0)
	sign_box.content_margin_left = 12
	sign_box.content_margin_right = 14
	sign_box.content_margin_top = 7
	sign_box.content_margin_bottom = 7
	banner.add_theme_stylebox_override(&"panel", sign_box)
	banner.custom_minimum_size = Vector2(206, 0)
	_place(banner, Control.PRESET_TOP_LEFT, Vector2(104, 14))
	var row := HBoxContainer.new()
	row.add_theme_constant_override(&"separation", 10)
	banner.add_child(row)
	var arrow_holder := Control.new()
	arrow_holder.custom_minimum_size = Vector2(30, 34)
	row.add_child(arrow_holder)
	var arrow := Polygon2D.new()
	arrow.polygon = PackedVector2Array(ARROW_AHEAD)
	arrow_holder.add_child(arrow)
	_banner_arrow = arrow
	var words := VBoxContainer.new()
	words.add_theme_constant_override(&"separation", -2)
	row.add_child(words)
	_banner_top = _text(instruction, body_font, 13, Color.WHITE)
	words.add_child(_banner_top)
	_banner_name = _text(_short(route.display_name if route else ""), number_font, 26, Color.WHITE)
	words.add_child(_banner_name)

	var mirror := PanelContainer.new()
	var frame := _box(Color(0.082, 0.094, 0.11), 9, Color(0.082, 0.094, 0.11), 4)
	frame.corner_radius_bottom_left = 17
	frame.corner_radius_bottom_right = 17
	mirror.add_theme_stylebox_override(&"panel", frame)
	_place(mirror, Control.PRESET_CENTER_TOP, Vector2(-MIRROR_SIZE.x * 0.5 - 4.0, 6))
	var port := SubViewport.new()
	port.size = Vector2i(MIRROR_SIZE * 2.0)
	port.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(port)
	_mirror_camera = Camera3D.new()
	_mirror_camera.fov = 30.0
	_mirror_camera.far = 400.0
	port.add_child(_mirror_camera)
	_mirror_camera.current = true
	var glass := TextureRect.new()
	glass.texture = port.get_texture()
	glass.custom_minimum_size = MIRROR_SIZE
	glass.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	glass.stretch_mode = TextureRect.STRETCH_SCALE
	glass.flip_h = true  # a mirror shows left and right swapped
	glass.mouse_filter = Control.MOUSE_FILTER_IGNORE
	mirror.add_child(glass)

	var mistakes := PanelContainer.new()
	var pill := _box(PANEL, 12, PANEL_EDGE, 1)
	pill.content_margin_left = 15
	pill.content_margin_right = 15
	mistakes.add_theme_stylebox_override(&"panel", pill)
	mistakes.custom_minimum_size = Vector2(0, 46)
	var mistakes_text := _text("0 mistakes", body_font, 14, Color.WHITE)
	mistakes_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	mistakes.add_child(mistakes_text)
	_place(mistakes, Control.PRESET_TOP_RIGHT, Vector2(-SIDE_MARGIN - 96.0, 18))

	var look_left := _button("Look left", Vector2(96, 50), _box(PANEL, 25, PANEL_EDGE, 1))
	_place(look_left, Control.PRESET_CENTER_LEFT, Vector2(SIDE_MARGIN, -48))
	_hold(look_left, &"look_left")
	var look_right := _button("Look right", Vector2(104, 50), _box(PANEL, 25, PANEL_EDGE, 1))
	_place(look_right, Control.PRESET_CENTER_RIGHT, Vector2(-SIDE_MARGIN - 104.0, -48))
	_hold(look_right, &"look_right")

	if route != null:
		var credit := _text(route.credit, body_font, 8, Color(1, 1, 1, 0.75))
		_place(credit, Control.PRESET_CENTER_BOTTOM, Vector2(-70, -12))


func _build_left() -> void:
	_wheel = SteeringWheelControl.new()
	_wheel.texture = wheel_texture
	_wheel.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_wheel.stretch_mode = TextureRect.STRETCH_SCALE
	_wheel.custom_minimum_size = Vector2(WHEEL_PX, WHEEL_PX)
	_wheel.size = Vector2(WHEEL_PX, WHEEL_PX)
	_wheel.modulate = Color(1.22, 1.22, 1.22)
	_place(_wheel, Control.PRESET_BOTTOM_LEFT, Vector2(40, -6))

	var column := VBoxContainer.new()
	column.add_theme_constant_override(&"separation", 8)
	_place(column, Control.PRESET_BOTTOM_LEFT, Vector2(40.0 + WHEEL_PX + 12.0, -120))
	var arrows := HBoxContainer.new()
	arrows.add_theme_constant_override(&"separation", 6)
	column.add_child(arrows)
	for side: RoadVehicle.Indicator in [RoadVehicle.Indicator.LEFT, RoadVehicle.Indicator.RIGHT]:
		var button := _button("", Vector2(50, 42), _box(PANEL, 10, PANEL_EDGE, 1))
		var shape := Polygon2D.new()
		var flip := -1.0 if side == RoadVehicle.Indicator.RIGHT else 1.0
		var points := PackedVector2Array()
		for p: Vector2 in [
			Vector2(-9, 0),
			Vector2(0, -8),
			Vector2(0, -3),
			Vector2(9, -3),
			Vector2(9, 3),
			Vector2(0, 3),
			Vector2(0, 8)
		]:
			points.append(Vector2(25.0 + p.x * flip, 21.0 + p.y))
		shape.polygon = points
		shape.name = "Arrow"
		button.add_child(shape)
		button.pressed.connect(_toggle_indicator.bind(side))
		arrows.add_child(button)
		_indicator_buttons[side] = button
	var speed_box := PanelContainer.new()
	var speed_style := _box(PANEL, 12, PANEL_EDGE, 1)
	speed_style.content_margin_left = 14
	speed_style.content_margin_right = 14
	speed_style.content_margin_top = 2
	speed_style.content_margin_bottom = 4
	speed_box.add_theme_stylebox_override(&"panel", speed_style)
	column.add_child(speed_box)
	var speed_row := HBoxContainer.new()
	speed_row.add_theme_constant_override(&"separation", 6)
	speed_box.add_child(speed_row)
	_speed = _text("0", number_font, 36, Color.WHITE)
	_speed.custom_minimum_size = Vector2(34, 0)
	speed_row.add_child(_speed)
	var unit := _text("km/h", body_font, 13, Color.WHITE)
	unit.size_flags_vertical = Control.SIZE_SHRINK_END
	speed_row.add_child(unit)


func _build_right() -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override(&"separation", 9)
	row.alignment = BoxContainer.ALIGNMENT_END
	_place(row, Control.PRESET_BOTTOM_RIGHT, Vector2(-SIDE_MARGIN - 261.0, -18.0 - 118.0))
	row.custom_minimum_size = Vector2(261, 118)

	var gears := PanelContainer.new()
	var gear_style := _box(PANEL, 12, PANEL_EDGE, 1)
	gear_style.set_content_margin_all(4)
	gears.add_theme_stylebox_override(&"panel", gear_style)
	gears.size_flags_vertical = Control.SIZE_SHRINK_END
	row.add_child(gears)
	var gear_column := VBoxContainer.new()
	gear_column.add_theme_constant_override(&"separation", 0)
	gears.add_child(gear_column)
	gear_column.add_child(_chevron(true))
	_gear = _text("1", number_font, 28, Color.WHITE)
	_gear.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	gear_column.add_child(_gear)
	gear_column.add_child(_chevron(false))

	for label: String in PEDALS:
		var spec: Array = PEDALS[label]
		var pedal := _button(label, Vector2(60, spec[2]), _box(spec[0], 10, spec[1], 2))
		pedal.add_theme_font_override(&"font", bold_font)
		pedal.alignment = HORIZONTAL_ALIGNMENT_CENTER
		pedal.size_flags_vertical = Control.SIZE_SHRINK_END
		for i: int in 4:
			var groove := ColorRect.new()
			groove.color = Color(0, 0, 0, 0.38)
			groove.size = Vector2(38, 5)
			groove.position = Vector2(11, 12.0 + 13.0 * float(i))
			groove.mouse_filter = Control.MOUSE_FILTER_IGNORE
			pedal.add_child(groove)
		pedal.add_theme_constant_override(&"align_to_largest_stylebox", 0)
		var words := pedal.get_theme_stylebox(&"normal").duplicate() as StyleBoxFlat
		words.content_margin_top = spec[2] - 30.0
		for state: StringName in [&"normal", &"hover", &"pressed", &"focus"]:
			pedal.add_theme_stylebox_override(state, words)
		_hold(pedal, spec[3])
		row.add_child(pedal)
		if label == "Clutch":
			_clutch = pedal


func _toggle_indicator(side: RoadVehicle.Indicator) -> void:
	if vehicle != null:
		vehicle.indicator = RoadVehicle.Indicator.OFF if vehicle.indicator == side else side


func _style_indicator(button: Button, on: bool, lit: bool) -> void:
	var style := _box(
		INDICATOR_ON_FILL if on else PANEL, 10, INDICATOR_ON if on else PANEL_EDGE, 2 if on else 1
	)
	for state: StringName in [&"normal", &"hover", &"pressed", &"focus"]:
		button.add_theme_stylebox_override(state, style)
	var arrow := button.get_node("Arrow") as Polygon2D
	arrow.color = INDICATOR_ON if lit else (INDICATOR_ON.darkened(0.45) if on else MUTED)


func _short(street: String) -> String:
	return street.get_slice(",", 0).replace("Road", "Rd").replace("Street", "St")


## Announce the planned turn before it, show it through the bend, then name the new street.
func _update_banner() -> void:
	if planned_drive == null or planned_drive.turn_at_m < 0.0:
		return
	var to_turn := planned_drive.turn_at_m - planned_drive.distance_of(vehicle.global_position)
	var points := ARROW_AHEAD
	if to_turn > announce_turn_m:
		_banner_top.text = instruction
		_banner_name.text = _short(route.display_name)
	elif to_turn > -planned_drive.turn_length_m:
		var side := "left" if planned_drive.turn_is_left else "right"
		_banner_top.text = (
			"Turn %s in %d m" % [side, int(to_turn / 10.0) * 10] if to_turn > 10.0 else "Turn %s" % side
		)
		_banner_name.text = _short(planned_drive.turn_into_name)
		points = ARROW_LEFT
	else:
		_banner_top.text = instruction
		_banner_name.text = _short(planned_drive.turn_into_name)
	var shape := PackedVector2Array(points)
	if points == ARROW_LEFT and not planned_drive.turn_is_left:
		for i: int in shape.size():
			shape[i].x = 30.0 - shape[i].x
	_banner_arrow.polygon = shape


func _chevron(up: bool) -> Control:
	var key := Panel.new()
	key.custom_minimum_size = Vector2(46, 40)
	key.add_theme_stylebox_override(&"panel", _box(KEY, 9, KEY, 0))
	var mark := Line2D.new()
	mark.width = 2.6
	mark.default_color = Color.WHITE
	mark.joint_mode = Line2D.LINE_JOINT_ROUND
	mark.begin_cap_mode = Line2D.LINE_CAP_ROUND
	mark.end_cap_mode = Line2D.LINE_CAP_ROUND
	var tip := 16.0 if up else 24.0
	var base := 24.0 if up else 16.0
	mark.points = PackedVector2Array([Vector2(16, base), Vector2(23, tip), Vector2(30, base)])
	key.add_child(mark)
	return key


func _box(fill: Color, radius: int, edge: Color, edge_width: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = edge
	style.set_border_width_all(edge_width)
	style.set_corner_radius_all(radius)
	style.anti_aliasing_size = 0.6
	return style


func _text(words: String, font: Font, size: int, colour: Color) -> Label:
	var label := Label.new()
	label.text = words
	label.add_theme_font_override(&"font", font)
	label.add_theme_font_size_override(&"font_size", size)
	label.add_theme_color_override(&"font_color", colour)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label


func _button(words: String, least: Vector2, style: StyleBoxFlat) -> Button:
	var button := Button.new()
	button.text = words
	button.custom_minimum_size = least
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_override(&"font", bold_font)
	button.add_theme_font_size_override(&"font_size", 14)
	for state: StringName in [&"normal", &"hover", &"pressed", &"focus"]:
		button.add_theme_stylebox_override(state, style)
	return button


func _place(node: Control, preset: Control.LayoutPreset, offset: Vector2) -> void:
	_root.add_child(node)
	node.set_anchors_and_offsets_preset(preset)
	node.position += offset


## Keeps an input action held for as long as the button is.
func _hold(button: Button, action: StringName) -> void:
	button.button_down.connect(Input.action_press.bind(action))
	button.button_up.connect(Input.action_release.bind(action))
