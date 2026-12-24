extends Node3D
## The one-street test: Somerset Road in Green Point with the hatchback, two signals and two other cars.
## Run with "-- --demo" after the scene path and the player's car drives itself (used to record clips).

const DEMO_FLAG := "--demo"
## "--start-m=285" puts the player's car that far along the street, to look at one spot.
const START_FLAG := "--start-m="

@export var route: StreetRoute
## The planned drive the autopilot follows in a demo: along the road, then a turn.
@export var demo_route: StreetRoute
@export var player_scene: PackedScene
@export var traffic_scene: PackedScene
## The player's car drives itself. Also switched on by the --demo flag.
@export var demo: bool = false

@export_group("Signals")
@export_range(2.0, 60.0, 0.5) var green_s: float = 8.0
@export_range(2.0, 6.0, 0.5) var amber_s: float = 3.0
@export_range(2.0, 60.0, 0.5) var red_s: float = 7.0
@export_range(0.0, 60.0, 0.5) var junction_offset_s: float = 6.0
## Far-side faces stand this far past the middle of the crossing: 7 m beyond the stop line (6 m is the least).
@export_range(1.5, 12.0, 0.1) var far_face_past_crossing_m: float = 2.5
@export_range(6.0, 30.0, 0.5) var junction_far_face_m: float = 14.0
@export_range(0.0, 1.0, 0.05) var kerb_from_lane_m: float = 0.35
## Posts stand at least 0.5 m back from the road edge.
@export_range(0.5, 2.0, 0.05) var post_from_kerb_m: float = 0.7
@export_range(0.0, 0.3, 0.01) var pavement_height_m: float = 0.15
@export_range(2.0, 3.0, 0.05) var pedestrian_head_height_m: float = 2.45
@export_range(1.0, 6.0, 0.1) var amber_stop_decel_ms2: float = 3.5
@export_range(10.0, 60.0, 1.0) var junction_within_m: float = 30.0
@export_range(8.0, 40.0, 1.0) var off_street_m: float = 14.0

@export_group("Start")
@export_range(0.0, 400.0, 1.0) var player_start_m: float = 150.0
@export_range(0.0, 400.0, 1.0) var car_ahead_start_m: float = 205.0
@export_range(0.0, 400.0, 1.0) var oncoming_start_m: float = 392.0
@export var car_ahead_colour: Color = Color(0.9, 0.9, 0.88)
@export var oncoming_colour: Color = Color(0.62, 0.06, 0.05)
@export_range(20.0, 80.0, 1.0) var demo_cruise_kmh: float = 54.0
@export var leaves_path: NodePath = ^"Street/TreeLeaves"
@export var sun_angles_deg: Vector3 = Vector3(-48.0, 150.0, 0.0)

var _clock_s: float = 0.0
## Each entry: {"at": metres, "junction": bool, "lights": Array[TrafficLight], "offset": seconds}
var _signals: Array[Dictionary] = []

@onready var _sun: DirectionalLight3D = %Sun
@onready var _camera: ChaseCamera = %ChaseCamera
@onready var _hud: DriveHud = %DriveHud


func _ready() -> void:
	_sun.rotation_degrees = sun_angles_deg
	_make_leaves_cut_out()
	_build_signals()
	demo = demo or DEMO_FLAG in OS.get_cmdline_user_args()
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with(START_FLAG):
			player_start_m = argument.trim_prefix(START_FLAG).to_float()
	var player := _spawn(player_scene, player_start_m, 0, false, Color(0, 0, 0, 0))
	player.name = "Player"
	if demo:
		_add_traffic_driver(player, 0, false, demo_cruise_kmh, demo_route if demo_route else route)
		_hud.planned_drive = demo_route
	else:
		player.add_child(PlayerDriver.new())
	var ahead := _spawn(traffic_scene, car_ahead_start_m, 1, false, car_ahead_colour)
	_add_traffic_driver(ahead, 1, false, 44.0)
	var oncoming := _spawn(traffic_scene, oncoming_start_m, 0, true, oncoming_colour)
	_add_traffic_driver(oncoming, 0, true, 48.0)
	_camera.target = player
	_camera.global_transform = player.global_transform.translated_local(Vector3(0.0, 2.3, 6.4))
	_hud.vehicle = player
	_update_signals()


func _process(delta: float) -> void:
	_clock_s += delta
	_update_signals()


## How far ahead the next stop line is that a driver at this position must stop at. INF when none.
func stop_distance(position_now: Vector3, against_flow: bool, speed_ms: float) -> float:
	var here_m := route.distance_of(position_now)
	if position_now.distance_to(route.sample(here_m).origin) > off_street_m:
		return INF  # the car has turned off this street
	var nearest := INF
	for entry: Dictionary in _signals:
		if against_flow and entry["junction"]:
			continue
		var line_m: float = entry["backward_stop"] if against_flow else entry["forward_stop"]
		var gap := (here_m - line_m) if against_flow else (line_m - here_m)
		if gap < -0.5 or gap > nearest:
			continue
		var state := _state_at(entry["offset"])
		var can_stop := gap > speed_ms * speed_ms / (2.0 * amber_stop_decel_ms2)
		if state == TrafficLight.State.RED or (state == TrafficLight.State.AMBER and can_stop):
			nearest = gap
	return nearest


## Leaf textures carry a cut-out shape; draw them with hard edges and from both sides.
func _make_leaves_cut_out() -> void:
	var leaves := get_node_or_null(leaves_path) as MeshInstance3D
	if leaves == null or leaves.mesh == null:
		return
	var material := leaves.mesh.surface_get_material(0) as StandardMaterial3D
	if material == null:
		return
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	material.alpha_scissor_threshold = 0.5
	material.cull_mode = BaseMaterial3D.CULL_DISABLED


func _spawn(scene: PackedScene, at_m: float, lane: int, against_flow: bool, colour: Color) -> RoadVehicle:
	var vehicle := scene.instantiate() as RoadVehicle
	vehicle.paint_color = colour
	vehicle.transform = route.sample(at_m, route.lane_offset(lane, against_flow), against_flow)
	add_child(vehicle)
	return vehicle


func _add_traffic_driver(
	vehicle: RoadVehicle, lane: int, against_flow: bool, cruise_kmh: float, along: StreetRoute = null
) -> void:
	var driver := TrafficDriver.new()
	driver.route = along if along else route
	driver.lane = lane
	driver.against_flow = against_flow
	driver.cruise_kmh = cruise_kmh
	driver.stop_query = stop_distance
	vehicle.add_child(driver)


## Signal posts by the rules in docs/road_rules.md: for each approach two faces beyond the stop line,
## one on each side of the road, and one at the stop line on the left.
func _build_signals() -> void:
	var post := route.lane_width_m * float(route.lanes_each_way) + kerb_from_lane_m + post_from_kerb_m
	var length := route.get_length()
	for index: int in route.signal_distances_m.size():
		var at_m := route.signal_distances_m[index]
		var stops: Array[float] = [route.forward_stop_lines_m[index], route.backward_stop_lines_m[index]]
		var junction := length - at_m < junction_within_m
		var lights: Array[TrafficLight] = []
		var walkers: Array[TrafficLight] = []
		if junction:
			# at_m is the stop line itself
			lights.append(_add_light(route.sample(at_m, post), PI))
			lights.append(_add_light(route.sample(at_m + junction_far_face_m, post), PI))
			lights.append(_add_light(route.sample(at_m + junction_far_face_m, -post), PI))
		else:
			# at_m is the middle of the pedestrian crossing
			for way: float in [1.0, -1.0]:
				var turn := PI if way > 0.0 else 0.0
				var stop_m := stops[0] if way > 0.0 else stops[1]
				lights.append(_add_light(route.sample(stop_m, way * post), turn))
				lights.append(
					_add_light(route.sample(at_m + way * far_face_past_crossing_m, way * post), turn)
				)
				lights.append(
					_add_light(route.sample(at_m + way * far_face_past_crossing_m, -way * post), turn)
				)
				walkers.append(_add_light(route.sample(at_m, way * (post + 0.5)), -way * PI * 0.5, true))
		(
			_signals
			. append(
				{
					"at": at_m,
					"forward_stop": stops[0],
					"backward_stop": stops[1],
					"junction": junction,
					"lights": lights,
					"walkers": walkers,
					"offset": junction_offset_s if junction else 0.0,
				}
			)
		)


func _add_light(place: Transform3D, turn: float, pedestrian: bool = false) -> TrafficLight:
	var light := TrafficLight.new()
	light.pedestrian = pedestrian
	if pedestrian:
		light.head_height_m = pedestrian_head_height_m
	add_child(light)
	light.global_transform = place.rotated_local(Vector3.UP, turn)
	light.position.y = pavement_height_m
	return light


func _state_at(offset_s: float) -> TrafficLight.State:
	var cycle := green_s + amber_s + red_s
	var t := fposmod(_clock_s + offset_s, cycle)
	if t < green_s:
		return TrafficLight.State.GREEN
	if t < green_s + amber_s:
		return TrafficLight.State.AMBER
	return TrafficLight.State.RED


func _update_signals() -> void:
	for entry: Dictionary in _signals:
		var state := _state_at(entry["offset"])
		for light: TrafficLight in entry["lights"]:
			light.state = state
		var walk := TrafficLight.State.GREEN if state == TrafficLight.State.RED else TrafficLight.State.RED
		for light: TrafficLight in entry["walkers"]:
			light.state = walk
