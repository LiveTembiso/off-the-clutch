class_name TrafficLight
extends Node3D
## A South African three-lamp traffic signal on a pole. The sequence is green, amber, red, green.
## The pole stands at this node's origin and the lamps face this node's -Z.

signal state_changed(state: State)

enum State { RED, AMBER, GREEN }

const LAMP_COLOURS: Dictionary[State, Color] = {
	State.RED: Color(1.0, 0.08, 0.05),
	State.AMBER: Color(1.0, 0.62, 0.0),
	State.GREEN: Color(0.1, 1.0, 0.35),
}

const POST_YELLOW := Color(0.96, 0.69, 0.05)
const BACKBOARD_WIDTH_M := 0.5
const BACKBOARD_BORDER_M := 0.05
const LAMP_GAP_M := 0.3
const LENS_RADIUS_M := 0.1

## Height of the middle of the face. The lowest light then sits about 2.5 m up (the rule is 2.3 to 3 m).
@export_range(2.0, 6.0, 0.1) var head_height_m: float = 2.8
## A two-light face for people on foot: red man above green man.
@export var pedestrian: bool = false
@export var state: State = State.RED:
	set = set_state

var _lamps: Dictionary[State, StandardMaterial3D] = {}


func _ready() -> void:
	_build()
	_show_state()


func set_state(value: State) -> void:
	if state == value:
		return
	state = value
	_show_state()
	state_changed.emit(value)


func _build() -> void:
	# Posts are golden yellow; each vehicle face has a black backboard with a white border (docs/road_rules.md).
	var post_paint := StandardMaterial3D.new()
	post_paint.albedo_color = POST_YELLOW
	post_paint.roughness = 0.5
	var pole := CylinderMesh.new()
	pole.top_radius = 0.055
	pole.bottom_radius = 0.065
	pole.height = head_height_m + (0.75 if not pedestrian else 0.35)
	pole.radial_segments = 12
	_add_mesh(pole, post_paint, Vector3(0.0, pole.height * 0.5, 0.0))

	var black := StandardMaterial3D.new()
	black.albedo_color = Color(0.03, 0.03, 0.03)
	black.roughness = 0.6
	var order: Array[State] = [State.RED, State.AMBER, State.GREEN]
	if pedestrian:
		order = [State.RED, State.GREEN]
	var tall := LAMP_GAP_M * float(order.size())
	if not pedestrian:
		var white := StandardMaterial3D.new()
		white.albedo_color = Color(0.93, 0.93, 0.91)
		var border := BoxMesh.new()
		border.size = Vector3(BACKBOARD_WIDTH_M, tall + 0.28, 0.03)
		_add_mesh(border, white, Vector3(0.0, head_height_m, -0.09))
		var board := BoxMesh.new()
		board.size = Vector3(
			BACKBOARD_WIDTH_M - BACKBOARD_BORDER_M * 2.0, tall + 0.28 - BACKBOARD_BORDER_M * 2.0, 0.03
		)
		_add_mesh(board, black, Vector3(0.0, head_height_m, -0.1))
	var head := BoxMesh.new()
	head.size = Vector3(0.3, tall, 0.2)
	_add_mesh(head, black, Vector3(0.0, head_height_m, -0.2))

	var top := head_height_m + LAMP_GAP_M * float(order.size() - 1) * 0.5
	for i: int in order.size():
		var lamp := StandardMaterial3D.new()
		lamp.albedo_color = LAMP_COLOURS[order[i]].darkened(0.8)
		lamp.emission = LAMP_COLOURS[order[i]]
		lamp.emission_energy_multiplier = 3.0
		var lens := SphereMesh.new()
		lens.radius = LENS_RADIUS_M
		lens.height = 0.08
		lens.radial_segments = 20
		lens.rings = 8
		_add_mesh(lens, lamp, Vector3(0.0, top - LAMP_GAP_M * float(i), -0.3))
		var hood := BoxMesh.new()
		hood.size = Vector3(LENS_RADIUS_M * 2.3, 0.02, 0.16)
		_add_mesh(hood, black, Vector3(0.0, top - LAMP_GAP_M * float(i) + LENS_RADIUS_M + 0.02, -0.36))
		_lamps[order[i]] = lamp


func _add_mesh(mesh: Mesh, material: Material, at: Vector3) -> void:
	var instance := MeshInstance3D.new()
	instance.mesh = mesh
	instance.material_override = material
	instance.position = at
	add_child(instance)


func _show_state() -> void:
	for lamp_state: State in _lamps:
		_lamps[lamp_state].emission_enabled = lamp_state == state
