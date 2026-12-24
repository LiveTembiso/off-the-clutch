class_name ChaseCamera
extends Camera3D
## Follows a vehicle from behind and a little above, smoothing out its movement.

@export var target: Node3D
@export_range(3.0, 15.0, 0.1) var distance_m: float = 6.4
@export_range(1.0, 6.0, 0.1) var height_m: float = 2.3
@export_range(0.0, 3.0, 0.1) var look_height_m: float = 1.1
@export_range(1.0, 20.0, 0.5) var follow_speed: float = 5.0


func _ready() -> void:
	top_level = true
	if target != null:
		global_transform = _wanted()


func _physics_process(delta: float) -> void:
	if target == null:
		return
	var wanted := _wanted()
	var weight := 1.0 - exp(-follow_speed * delta)
	global_position = global_position.lerp(wanted.origin, weight)
	look_at(target.global_position + Vector3.UP * look_height_m, Vector3.UP)


func _wanted() -> Transform3D:
	var back := target.global_transform.basis.z
	back.y = 0.0
	back = back.normalized()
	var origin := target.global_position + back * distance_m + Vector3.UP * height_m
	var aim := target.global_position + Vector3.UP * look_height_m
	return Transform3D(Basis.IDENTITY, origin).looking_at(aim, Vector3.UP)
