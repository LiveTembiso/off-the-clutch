class_name StreetRoute
extends Resource
## The drivable centre line of one street, in metres, with its lanes and signalled stop lines.
## Made by tools/import_street.py from OpenStreetMap data.

@export var display_name: String = ""
@export var credit: String = ""
@export var centre_line: PackedVector3Array = PackedVector3Array()
## True when centre_line is the exact line to drive on (a planned drive with turns), not a road's middle.
@export var centre_line_is_path: bool = false
## For a planned drive: where its turn begins, how long the bend is, which way, and the street it enters.
## turn_at_m is -1 when the drive has no turn.
@export var turn_at_m: float = -1.0
@export var turn_length_m: float = 0.0
@export var turn_is_left: bool = true
@export var turn_into_name: String = ""
@export_range(2.5, 4.0, 0.05) var lane_width_m: float = 3.2
@export_range(1, 4) var lanes_each_way: int = 2
@export_range(20.0, 120.0, 10.0) var speed_limit_kmh: float = 60.0
## Distance along the centre line of each traffic signal's crossing point.
@export var signal_distances_m: PackedFloat32Array = PackedFloat32Array()
## The stop line for each signal, for traffic going with and against the direction of increasing distance.
## A stop line is always before any side road that opens ahead of the crossing. -1 means no stop line.
@export var forward_stop_lines_m: PackedFloat32Array = PackedFloat32Array()
@export var backward_stop_lines_m: PackedFloat32Array = PackedFloat32Array()
## Where side roads open onto this street: pairs of from and to distances. Nobody may wait inside one.
@export var side_road_spans_m: PackedFloat32Array = PackedFloat32Array()


func get_length() -> float:
	var total := 0.0
	for i: int in centre_line.size() - 1:
		total += centre_line[i].distance_to(centre_line[i + 1])
	return total


## Position and facing at a distance along the street. offset_left_m moves the point to the
## left of the direction of increasing distance (South African traffic keeps left).
## Set against_flow for traffic coming the other way: the result then faces backwards.
func sample(distance_m: float, offset_left_m: float = 0.0, against_flow: bool = false) -> Transform3D:
	# Distances past either end carry on in a straight line, so things can stand just beyond the stretch.
	var remaining := distance_m
	var last := centre_line.size() - 2
	for i: int in centre_line.size() - 1:
		var a := centre_line[i]
		var b := centre_line[i + 1]
		var segment := a.distance_to(b)
		if remaining <= segment or i == last:  # the first segment also takes negative distances
			var forward := (b - a).normalized()
			var left := Vector3(forward.z, 0.0, -forward.x)
			var origin := a + forward * remaining + left * offset_left_m
			var facing := -forward if against_flow else forward
			return Transform3D(Basis.looking_at(facing, Vector3.UP), origin)
		remaining -= segment
	return Transform3D.IDENTITY


## Distance along the street of the point nearest to a world position.
func distance_of(point: Vector3) -> float:
	var best := INF
	var best_distance := 0.0
	var run := 0.0
	for i: int in centre_line.size() - 1:
		var a := centre_line[i]
		var b := centre_line[i + 1]
		var segment := a.distance_to(b)
		var t := clampf((point - a).dot(b - a) / (segment * segment), 0.0, 1.0)
		var gap := point.distance_squared_to(a.lerp(b, t))
		if gap < best:
			best = gap
			best_distance = run + t * segment
		run += segment
	return best_distance


## Lane centre offset for sample(). Lane 0 is next to the kerb, the highest lane is by the centre line.
func lane_offset(lane: int, against_flow: bool = false) -> float:
	if centre_line_is_path:
		return 0.0
	var from_centre := (float(lanes_each_way - lane) - 0.5) * lane_width_m
	return -from_centre if against_flow else from_centre


## True when any part of the stretch from_m to to_m lies across the mouth of a side road.
func is_across_side_road(from_m: float, to_m: float) -> bool:
	for i: int in range(0, side_road_spans_m.size() - 1, 2):
		if to_m > side_road_spans_m[i] and from_m < side_road_spans_m[i + 1]:
			return true
	return false
