class_name TrafficDriver
extends Node
## Drives the RoadVehicle it is a child of along one lane of a StreetRoute: keeps to the speed
## limit, stops for red and amber signals, and holds back from the vehicle ahead.

@export var route: StreetRoute
@export_range(0, 3) var lane: int = 0
@export var against_flow: bool = false
@export_range(10.0, 120.0, 1.0) var cruise_kmh: float = 50.0
@export_range(3.0, 20.0, 0.5) var look_ahead_m: float = 7.0
@export_range(0.2, 1.5, 0.05) var look_ahead_time_s: float = 0.55
@export_range(1.5, 6.0, 0.1) var look_ahead_min_m: float = 2.6
## Sideways grip the driver is willing to use in a bend; sets how slowly corners are taken.
@export_range(0.5, 4.0, 0.1) var bend_accel_ms2: float = 1.6
@export_range(5.0, 40.0, 1.0) var bend_sight_m: float = 16.0
## How far before a turn the indicator goes on.
@export_range(15.0, 80.0, 1.0) var signal_before_turn_m: float = 45.0
@export_range(0.5, 5.0, 0.1) var comfort_decel_ms2: float = 2.6
@export_range(0.1, 2.0, 0.05) var brake_gain: float = 0.7
@export_range(2.0, 10.0, 0.5) var gap_m: float = 5.0
@export_range(0.2, 3.0, 0.1) var stop_before_line_m: float = 1.0
@export_range(10.0, 60.0, 1.0) var sight_m: float = 35.0
@export_range(0.0, 20.0, 0.5) var stop_short_of_end_m: float = 10.0

## Set by the street: given the car's position, returns the distance to the next stop line that must be
## obeyed, or INF.
var stop_query: Callable = Callable()

var _vehicle: RoadVehicle
var _sight: RayCast3D


func _ready() -> void:
	_vehicle = get_parent() as RoadVehicle
	if _vehicle == null or route == null:
		push_error("TrafficDriver needs a RoadVehicle parent and a route")
		set_physics_process(false)
		return
	_sight = RayCast3D.new()
	_sight.name = "Sight"
	_sight.collision_mask = RoadVehicle.VEHICLE_LAYER
	_sight.position = Vector3(0.0, 0.7, -_vehicle.spec.length_m * 0.5 - 0.1)
	_sight.target_position = Vector3(0.0, 0.0, -sight_m)
	_vehicle.add_child.call_deferred(_sight)


func _physics_process(_delta: float) -> void:
	var here := route.distance_of(_vehicle.global_position)
	var direction := -1.0 if against_flow else 1.0
	var speed := _vehicle.get_forward_speed()
	var reach := clampf(speed * look_ahead_time_s, look_ahead_min_m, look_ahead_m)
	var aim := route.sample(here + direction * reach, route.lane_offset(lane, against_flow), against_flow)
	var local := _vehicle.to_local(aim.origin)
	_vehicle.steer_input = clampf(atan2(-local.x, -local.z) * 2.2, -1.0, 1.0)

	var nose := _vehicle.spec.length_m * 0.5
	var free_m := INF
	var end_m := (
		(here - stop_short_of_end_m) if against_flow else (route.get_length() - stop_short_of_end_m - here)
	)
	free_m = minf(free_m, end_m - nose)
	if stop_query.is_valid():
		var to_line: float = stop_query.call(_vehicle.global_position, against_flow, speed)
		free_m = minf(free_m, to_line - nose - stop_before_line_m)
	if _sight.is_inside_tree() and _sight.is_colliding():
		var ahead := _sight.global_position.distance_to(_sight.get_collision_point())
		free_m = minf(free_m, ahead - gap_m)

	var target := minf(cruise_kmh / 3.6, _bend_speed(here, direction))
	_signal_turn(here)
	if free_m < INF:
		target = minf(target, sqrt(maxf(0.0, 2.0 * comfort_decel_ms2 * free_m)))
	var error := target - speed
	if target < 0.3 and speed < 1.0:
		_vehicle.throttle = 0.0
		_vehicle.brake_input = 0.6
	elif error >= 0.0:
		_vehicle.throttle = clampf(error * 0.5, 0.0, 0.8)
		_vehicle.brake_input = 0.0
	else:
		_vehicle.throttle = 0.0
		_vehicle.brake_input = clampf(-error * brake_gain, 0.0, 1.0)


## The fastest speed for the bend coming up, judged from how much the road turns over the next stretch.
func _bend_speed(here: float, direction: float) -> float:
	var slowest := INF
	var offset := route.lane_offset(lane, against_flow)
	var step := 4.0
	var along := 0.0
	while along < bend_sight_m:
		var a := route.sample(here + direction * along, offset, against_flow).basis.z
		var b := route.sample(here + direction * (along + step), offset, against_flow).basis.z
		var turned := a.angle_to(b)
		if turned > 0.02:
			var radius := step / turned
			# Brake in time: a far-off bend allows more speed now than one right ahead.
			var allowed := sqrt(bend_accel_ms2 * radius)
			slowest = minf(slowest, sqrt(allowed * allowed + 2.0 * comfort_decel_ms2 * along))
		along += step
	return slowest


func _signal_turn(here: float) -> void:
	if route.turn_at_m < 0.0:
		return
	var to_turn := route.turn_at_m - here
	var side := RoadVehicle.Indicator.LEFT if route.turn_is_left else RoadVehicle.Indicator.RIGHT
	if to_turn < signal_before_turn_m and to_turn > -route.turn_length_m:
		_vehicle.indicator = side
	elif _vehicle.indicator == side:
		_vehicle.indicator = RoadVehicle.Indicator.OFF
