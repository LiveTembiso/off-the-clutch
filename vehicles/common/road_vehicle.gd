class_name RoadVehicle
extends VehicleBody3D
## A drivable road vehicle built from its VehicleSpec: wheels, collider, mass and lamps.
## Something else decides what it does: a PlayerDriver or a TrafficDriver sets the inputs below.

signal indicator_changed(state: Indicator)
signal gear_changed(gear: int)

enum Indicator { OFF, LEFT, RIGHT, HAZARD }

const VEHICLE_LAYER := 2
const WORLD_LAYER := 1
const GRAVITY_MS2 := 9.8
const WHEEL_NAMES: Array[String] = ["WheelFL", "WheelFR", "WheelRL", "WheelRR"]

@export var spec: VehicleSpec
@export var model_scene: PackedScene
## Leave fully transparent to keep the model's own paint.
@export var paint_color: Color = Color(0, 0, 0, 0)
@export_range(0.0, 1.0, 0.05) var paint_lacquer: float = 0.7

@export_group("Handling")
@export_range(10.0, 45.0, 0.5) var max_steer_deg: float = 34.0
@export_range(0.5, 6.0, 0.1) var steer_speed: float = 2.6
@export_range(1.0, 6.0, 0.1) var launch_accel_ms2: float = 2.7
@export_range(2.0, 12.0, 0.1) var brake_decel_ms2: float = 7.5
@export_range(10.0, 80.0, 1.0) var suspension_stiffness: float = 42.0
@export_range(0.05, 0.3, 0.01) var suspension_rest_m: float = 0.14
@export_range(0.5, 4.0, 0.05) var blink_hz: float = 1.5

@export_group("Gearbox")
## Speed in km/h at which the gearbox changes up out of each gear: first entry is first to second.
@export var change_up_kmh: PackedFloat32Array = PackedFloat32Array([16.0, 30.0, 46.0, 62.0])
@export_range(1.0, 15.0, 0.5) var change_down_margin_kmh: float = 6.0
@export_range(0.1, 1.0, 0.05) var change_time_s: float = 0.4

## Driver inputs. throttle and brake_input are 0 to 1; steer_input is -1 (right) to 1 (left).
var throttle: float = 0.0
var brake_input: float = 0.0
var steer_input: float = 0.0
var reversing: bool = false
var headlights_on: bool = false
var indicator: Indicator = Indicator.OFF:
	set = set_indicator

## Which forward gear is engaged, 1 upwards. In Easy mode the car changes gear by itself.
var gear: int = 1
## Seconds left of the current gear change; the clutch is down and the engine is not pulling.
var changing_s: float = 0.0

var _lamps: Dictionary[String, StandardMaterial3D] = {}
var _blink_time: float = 0.0


func _ready() -> void:
	if spec == null or model_scene == null:
		push_error("RoadVehicle needs a spec and a model scene")
		return
	mass = spec.mass_kg
	collision_layer = VEHICLE_LAYER
	collision_mask = WORLD_LAYER | VEHICLE_LAYER
	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0.0, spec.height_m * 0.3, -spec.length_m * 0.04)
	var model := model_scene.instantiate() as Node3D
	model.name = "Model"
	add_child(model)
	_build_collider()
	_build_wheels(model)
	_collect_lamps(model)
	_finish_paint(model)
	_update_lamps()


func _physics_process(delta: float) -> void:
	var speed := get_forward_speed()
	var steer_limit := deg_to_rad(max_steer_deg) / (1.0 + absf(speed) * 0.09)
	steering = move_toward(steering, steer_input * steer_limit, steer_speed * delta)
	var top_speed := spec.top_speed_kmh / 3.6
	var drive := 0.0
	if reversing:
		if speed > -6.0:
			drive = -throttle * mass * launch_accel_ms2 * 0.6
	elif speed < top_speed:
		var by_power := spec.power_kw * 1000.0 / maxf(speed, 1.0)
		drive = throttle * minf(mass * launch_accel_ms2, by_power)
	# The engine pushes a VehicleBody3D towards its +Z; this game's vehicles face -Z.
	_update_gear(speed * 3.6, delta)
	if changing_s > 0.0:
		drive = 0.0
	engine_force = -drive
	# VehicleBody3D.brake is an impulse per wheel per step, not a force.
	brake = brake_input * mass * brake_decel_ms2 * delta / float(spec.wheel_count)


func _process(delta: float) -> void:
	_blink_time += delta
	_update_lamps()


func is_changing_gear() -> bool:
	return changing_s > 0.0


func _update_gear(speed_kmh: float, delta: float) -> void:
	changing_s = maxf(0.0, changing_s - delta)
	if reversing or changing_s > 0.0:
		return
	var wanted := gear
	var top_gear := mini(spec.forward_gears, change_up_kmh.size() + 1)
	if gear < top_gear and speed_kmh > change_up_kmh[gear - 1]:
		wanted = gear + 1
	elif gear > 1 and speed_kmh < change_up_kmh[gear - 2] - change_down_margin_kmh:
		wanted = gear - 1
	if wanted != gear:
		gear = wanted
		changing_s = change_time_s
		gear_changed.emit(gear)


## Metres per second along the vehicle's nose. Negative when rolling backwards.
func get_forward_speed() -> float:
	return linear_velocity.dot(-global_transform.basis.z)


func get_speed_kmh() -> float:
	return absf(get_forward_speed()) * 3.6


func set_indicator(value: Indicator) -> void:
	if indicator == value:
		return
	indicator = value
	_blink_time = 0.0
	indicator_changed.emit(value)


func is_blink_lit() -> bool:
	return fmod(_blink_time * blink_hz, 1.0) < 0.5


func _build_collider() -> void:
	var box := BoxShape3D.new()
	var body_height := spec.height_m - spec.ground_clearance_m
	box.size = Vector3(spec.width_m, body_height, spec.length_m)
	var shape := CollisionShape3D.new()
	shape.name = "BodyCollider"
	shape.shape = box
	shape.position.y = spec.ground_clearance_m + body_height * 0.5
	add_child(shape)


func _build_wheels(model: Node3D) -> void:
	var front_z := -(spec.length_m * 0.5 - spec.front_overhang_m)
	var rear_z := front_z + spec.wheelbase_m
	var half_track := spec.track_m * 0.5
	var places: Array[Vector3] = [
		Vector3(-half_track, 0.0, front_z),
		Vector3(half_track, 0.0, front_z),
		Vector3(-half_track, 0.0, rear_z),
		Vector3(half_track, 0.0, rear_z),
	]
	var corner_load := mass * GRAVITY_MS2 / 4.0
	for i: int in WHEEL_NAMES.size():
		var wheel := VehicleWheel3D.new()
		wheel.name = WHEEL_NAMES[i] + "Physics"
		wheel.wheel_radius = spec.wheel_radius_m
		wheel.wheel_rest_length = suspension_rest_m
		wheel.suspension_travel = suspension_rest_m * 0.8
		wheel.suspension_stiffness = suspension_stiffness
		wheel.suspension_max_force = corner_load * 4.0
		wheel.damping_compression = 0.35 * 2.0 * sqrt(suspension_stiffness)
		wheel.damping_relaxation = 0.5 * 2.0 * sqrt(suspension_stiffness)
		wheel.wheel_friction_slip = 2.4 if i < 2 else 2.8
		wheel.wheel_roll_influence = 0.08
		wheel.use_as_steering = i < 2
		wheel.use_as_traction = i < 2
		# Spring force is stiffness x compression x mass, so four springs settle by g / (4 x stiffness).
		var sag := GRAVITY_MS2 / (4.0 * suspension_stiffness)
		wheel.position = places[i] + Vector3(0.0, spec.wheel_radius_m + suspension_rest_m - sag, 0.0)
		add_child(wheel)
		var mesh := model.get_node_or_null(WHEEL_NAMES[i]) as Node3D
		if mesh == null:
			push_warning("%s has no %s in its model" % [name, WHEEL_NAMES[i]])
			continue
		mesh.reparent(wheel, false)
		mesh.transform = Transform3D.IDENTITY


func _collect_lamps(model: Node3D) -> void:
	for node: Node in model.get_children():
		var mesh := node as MeshInstance3D
		if mesh == null or not String(mesh.name).begins_with("Lamp"):
			continue
		var material := mesh.get_active_material(0) as StandardMaterial3D
		if material == null:
			continue
		var own := material.duplicate() as StandardMaterial3D
		mesh.set_surface_override_material(0, own)
		_lamps[String(mesh.name)] = own


## Gives the paint its lacquer shine and, when asked, another colour.
func _finish_paint(model: Node3D) -> void:
	for node: Node in model.get_children():
		var mesh := node as MeshInstance3D
		if mesh == null or mesh.mesh == null:
			continue
		for surface: int in mesh.mesh.get_surface_count():
			var material := mesh.get_active_material(surface) as StandardMaterial3D
			if material != null and material.resource_name == "Paint":
				var own := material.duplicate() as StandardMaterial3D
				own.clearcoat_enabled = true
				own.clearcoat = paint_lacquer
				own.clearcoat_roughness = 0.08
				if paint_color.a > 0.0:
					own.albedo_color = paint_color
				mesh.set_surface_override_material(surface, own)


func _set_lamp(lamp: String, lit: bool, energy: float = 2.0) -> void:
	var material: StandardMaterial3D = _lamps.get(lamp)
	if material == null:
		return
	material.emission_enabled = lit
	material.emission_energy_multiplier = energy


func _update_lamps() -> void:
	var blink := is_blink_lit()
	var left := indicator == Indicator.LEFT or indicator == Indicator.HAZARD
	var right := indicator == Indicator.RIGHT or indicator == Indicator.HAZARD
	_set_lamp("LampIndicatorLeft", left and blink, 2.4)
	_set_lamp("LampIndicatorRight", right and blink, 2.4)
	_set_lamp("LampBrake", brake_input > 0.05, 2.4)
	_set_lamp("LampReverse", reversing, 2.0)
	_set_lamp("LampHead", headlights_on, 3.0)
	_set_lamp("LampTail", headlights_on, 0.8)
	_set_lamp("LampPlate", headlights_on, 1.0)
	_set_lamp("LampDaytime", not headlights_on, 1.2)
