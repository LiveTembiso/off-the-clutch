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

@export_range(2.5, 6.0, 0.1) var head_height_m: float = 3.1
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
	var metal := StandardMaterial3D.new()
	metal.albedo_color = Color(0.55, 0.57, 0.58)
	metal.metallic = 0.6
	metal.roughness = 0.45
	var pole := CylinderMesh.new()
	pole.top_radius = 0.06
	pole.bottom_radius = 0.07
	pole.height = head_height_m + 0.5
	pole.radial_segments = 12
	_add_mesh(pole, metal, Vector3(0.0, pole.height * 0.5, 0.0))

	var black := StandardMaterial3D.new()
	black.albedo_color = Color(0.03, 0.03, 0.03)
	black.roughness = 0.6
	var board := BoxMesh.new()
	board.size = Vector3(0.62, 1.34, 0.04)
	var white := StandardMaterial3D.new()
	white.albedo_color = Color(0.92, 0.92, 0.9)
	_add_mesh(board, white, Vector3(0.0, head_height_m, -0.1))
	var head := BoxMesh.new()
	head.size = Vector3(0.36, 1.08, 0.2)
	_add_mesh(head, black, Vector3(0.0, head_height_m, -0.2))

	var order: Array[State] = [State.RED, State.AMBER, State.GREEN]
	for i: int in order.size():
		var lamp := StandardMaterial3D.new()
		lamp.albedo_color = LAMP_COLOURS[order[i]].darkened(0.75)
		lamp.emission = LAMP_COLOURS[order[i]]
		lamp.emission_energy_multiplier = 4.0
		var lens := SphereMesh.new()
		lens.radius = 0.115
		lens.height = 0.1
		lens.radial_segments = 20
		lens.rings = 8
		_add_mesh(lens, lamp, Vector3(0.0, head_height_m + 0.34 - 0.34 * float(i), -0.31))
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
