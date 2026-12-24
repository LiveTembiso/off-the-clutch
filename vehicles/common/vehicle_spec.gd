class_name VehicleSpec
extends Resource
## Real-world measurements for one vehicle, in metres and kilograms.
## Models, wheels, cameras and physics are all built from these numbers,
## so a car's proportions stay true everywhere it appears.

enum LicenceCode { A, B, C1 }

@export var display_name: String = ""
@export var licence_code: LicenceCode = LicenceCode.B

@export_group("Body, metres")
@export_range(1.0, 15.0, 0.01) var length_m: float = 4.0
@export_range(0.5, 3.0, 0.01) var width_m: float = 1.75
@export_range(0.8, 4.0, 0.01) var height_m: float = 1.5
@export_range(0.8, 8.0, 0.01) var wheelbase_m: float = 2.55
@export_range(0.0, 2.6, 0.01) var track_m: float = 1.5
@export_range(0.05, 0.4, 0.005) var ground_clearance_m: float = 0.15
## Nose to the centre of the front wheels.
@export_range(0.2, 3.5, 0.01) var front_overhang_m: float = 0.8

@export_group("Wheels")
@export_range(2, 10) var wheel_count: int = 4
@export_range(0.2, 0.6, 0.005) var wheel_radius_m: float = 0.31

@export_group("Mass and performance")
@export_range(80.0, 20000.0, 1.0) var mass_kg: float = 1100.0
@export_range(5.0, 400.0, 1.0) var power_kw: float = 70.0
@export_range(40.0, 250.0, 1.0) var top_speed_kmh: float = 170.0
@export_range(3.0, 15.0, 0.1) var turning_circle_m: float = 10.4
@export_range(1, 8) var forward_gears: int = 5


## Problems with the numbers, empty when the spec is believable.
func get_problems() -> PackedStringArray:
	var problems := PackedStringArray()
	if display_name.is_empty():
		problems.append("display_name is empty")
	if wheelbase_m >= length_m:
		problems.append("wheelbase must be shorter than the body")
	if wheel_count > 2 and track_m >= width_m:
		problems.append("track must be narrower than the body")
	if front_overhang_m + wheelbase_m >= length_m:
		problems.append("front overhang plus wheelbase is longer than the body")
	if wheel_radius_m * 2.0 >= height_m:
		problems.append("wheels are taller than the vehicle")
	if mass_kg / (length_m * width_m) < 30.0:
		problems.append("mass is too low for this footprint")
	return problems
