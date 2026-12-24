extends SceneTree
## Drives the one-street test on autopilot and checks the cars behave. Run with:
##   godot --headless --script res://tests/test_street.gd
## Exits with code 1 when anything fails.

const STREET := "res://world/cape_town/streets/somerset_road/somerset_road_street.tscn"
const SECONDS := 45.0
const REPORT_EVERY_S := 3.0

var _failures: int = 0


func _initialize() -> void:
	var street := (load(STREET) as PackedScene).instantiate()
	street.set("demo", true)
	root.add_child(street)
	await process_frame
	var player := street.get_node("Player") as RoadVehicle
	var drive := street.get("demo_route") as StreetRoute
	var gears_seen: Dictionary[int, bool] = {}
	var indicated_left := false
	var route := street.get("route") as StreetRoute
	var start := route.distance_of(player.global_position)
	var top_kmh := 0.0
	var stopped_at_red := false
	var stopped_over_line := false
	var first_signal: float = route.signal_distances_m[0]
	var first_stop: float = route.forward_stop_lines_m[0]
	var nose := player.spec.length_m * 0.5
	var waited_in_junction := false
	var stop_zone_from_m := first_stop - 12.0
	# The nose (half the car ahead of its middle) must stay behind the stop line.
	var stop_zone_to_m := first_stop - nose
	var worst_tilt := 0.0
	var worst_off_lane := 0.0
	var ticks := int(SECONDS * 60.0)
	for tick: int in ticks:
		await physics_frame
		var here := route.distance_of(player.global_position)
		top_kmh = maxf(top_kmh, player.get_speed_kmh())
		gears_seen[player.gear] = true
		var to_turn := drive.turn_at_m - drive.distance_of(player.global_position)
		if to_turn > 0.0 and to_turn < 30.0 and player.indicator == RoadVehicle.Indicator.LEFT:
			indicated_left = true
		worst_tilt = maxf(worst_tilt, rad_to_deg(player.global_transform.basis.y.angle_to(Vector3.UP)))
		var lane_centre := drive.sample(drive.distance_of(player.global_position)).origin
		worst_off_lane = maxf(
			worst_off_lane,
			(
				Vector2(lane_centre.x - player.global_position.x, lane_centre.z - player.global_position.z)
				. length()
			)
		)
		if here > stop_zone_from_m and here < stop_zone_to_m and player.get_speed_kmh() < 0.5:
			stopped_at_red = true
		# Only while the car is still on the main road: after its turn these checks do not apply.
		var on_main := player.global_position.distance_to(route.sample(here).origin) < 8.0
		var waiting := on_main and player.get_speed_kmh() < 0.5
		if waiting and route.is_across_side_road(here - nose, here + nose):
			waited_in_junction = true
		if on_main and here > stop_zone_to_m and here < first_signal and player.get_speed_kmh() < 0.5:
			stopped_over_line = true
		if tick % int(REPORT_EVERY_S * 60.0) == 0:
			print(
				(
					"t=%4.1fs  at %6.1f m  %5.1f km/h  y=%.2f"
					% [tick / 60.0, here, player.get_speed_kmh(), player.global_position.y]
				)
			)
	var travelled := drive.distance_of(player.global_position) - start
	var into_side_street := player.global_position.distance_to(
		route.sample(route.distance_of(player.global_position)).origin
	)
	print(
		(
			"travelled %.0f m, top %.0f km/h, worst tilt %.1f deg, worst off lane %.2f m"
			% [travelled, top_kmh, worst_tilt, worst_off_lane]
		)
	)
	_expect(travelled > 170.0, "the car should finish the planned drive, got %.0f m" % travelled)
	_expect(
		into_side_street > 25.0,
		"the car should have turned into the side street, it is %.0f m from the main road" % into_side_street
	)
	_expect(indicated_left, "the car should indicate left before the turn")
	_expect(
		gears_seen.size() >= 3, "the car should go through at least three gears, saw %d" % gears_seen.size()
	)
	_expect(
		top_kmh > 40.0 and top_kmh < route.speed_limit_kmh + 3.0,
		"top speed %.0f km/h should be near the limit and not over it" % top_kmh
	)
	_expect(
		stopped_at_red, "the car should stop at the red pedestrian signal with its nose behind the stop line"
	)
	_expect(not waited_in_junction, "the car must never wait across the mouth of a side road")
	_expect(not stopped_over_line, "the car must not stop past the stop line")
	_expect(worst_tilt < 8.0, "the car should stay upright, tilted %.1f degrees" % worst_tilt)
	_expect(worst_off_lane < 1.3, "the car should hold its line, drifted %.2f m" % worst_off_lane)
	_expect(
		absf(player.global_position.y) < 0.12,
		"the car should sit on the road, y is %.2f" % player.global_position.y
	)
	for other: Node in street.get_children():
		var car := other as RoadVehicle
		if car != null and car != player:
			_expect(
				car.global_position.y > -0.2 and car.global_position.y < 0.2, "%s left the road" % car.name
			)
	print("Results: %d failed" % _failures)
	quit(1 if _failures > 0 else 0)


func _expect(ok: bool, message: String) -> void:
	if not ok:
		_failures += 1
		printerr("FAIL: " + message)
