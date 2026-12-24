class_name PlayerDriver
extends Node
## Turns the player's input actions into driving inputs for the RoadVehicle it is a child of.
## Easy mode only for now: no clutch or gears. Brake to a stop, keep holding, and the car reverses.

@export_range(0.2, 3.0, 0.1) var reverse_below_ms: float = 0.6

var _vehicle: RoadVehicle


func _ready() -> void:
	_vehicle = get_parent() as RoadVehicle
	if _vehicle == null:
		push_error("PlayerDriver must be a child of a RoadVehicle")
		set_physics_process(false)


func _physics_process(_delta: float) -> void:
	var go := Input.get_action_strength(&"accelerate")
	var stop := Input.get_action_strength(&"brake")
	var speed := _vehicle.get_forward_speed()
	_vehicle.steer_input = Input.get_axis(&"steer_right", &"steer_left")
	if _vehicle.reversing:
		if go > 0.0 and speed > -reverse_below_ms:
			_vehicle.reversing = false
	elif stop > 0.0 and go == 0.0 and speed < reverse_below_ms:
		_vehicle.reversing = true
	if _vehicle.reversing:
		_vehicle.throttle = stop
		_vehicle.brake_input = go
	else:
		_vehicle.throttle = go
		_vehicle.brake_input = stop


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"indicate_left"):
		_toggle(RoadVehicle.Indicator.LEFT)
	elif event.is_action_pressed(&"indicate_right"):
		_toggle(RoadVehicle.Indicator.RIGHT)


func _toggle(side: RoadVehicle.Indicator) -> void:
	_vehicle.indicator = RoadVehicle.Indicator.OFF if _vehicle.indicator == side else side
