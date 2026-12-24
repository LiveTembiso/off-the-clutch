class_name SteeringWheelControl
extends TextureRect
## The on-screen steering wheel. Drag it round to steer; let go and it centres itself.
## When nobody is dragging it, it follows the vehicle's own steering so it always tells the truth.

@export_range(45.0, 270.0, 5.0) var full_lock_deg: float = 120.0
@export_range(1.0, 20.0, 0.5) var return_speed: float = 8.0

## -1 (full right) to 1 (full left); what the wheel is asking for while it is being dragged.
var steer: float = 0.0
var dragging: bool = false
## Set every frame by the HUD when the wheel is not being dragged.
var shown_steer: float = 0.0

var _last_angle: float = 0.0


func _ready() -> void:
	pivot_offset = size * 0.5
	mouse_filter = Control.MOUSE_FILTER_STOP


func _process(delta: float) -> void:
	var target := steer if dragging else shown_steer
	var current := -rotation_degrees / full_lock_deg
	var next := lerpf(current, target, 1.0 - exp(-return_speed * delta))
	rotation_degrees = -next * full_lock_deg


func _gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch or event is InputEventMouseButton:
		var pressed: bool = event.get("pressed")
		dragging = pressed
		_last_angle = _angle_of(event.get("position"))
		if not pressed:
			steer = 0.0
			_send()
	elif dragging and (event is InputEventScreenDrag or event is InputEventMouseMotion):
		var angle := _angle_of(event.get("position"))
		var turned := rad_to_deg(angle_difference(_last_angle, angle))
		_last_angle = angle
		steer = clampf(steer - turned / full_lock_deg, -1.0, 1.0)
		_send()


func _angle_of(local: Vector2) -> float:
	# Events arrive in the wheel's own turned space; undo the turn so dragging stays steady.
	return (local - size * 0.5).rotated(rotation).angle()


func _send() -> void:
	Input.action_release(&"steer_left")
	Input.action_release(&"steer_right")
	if steer > 0.0:
		Input.action_press(&"steer_left", steer)
	elif steer < 0.0:
		Input.action_press(&"steer_right", -steer)
