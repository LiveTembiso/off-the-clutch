extends Node
## Registers the game's input actions in code so they live in one readable place.
## Keyboard defaults match the "Settings: keyboard" screen in the design.

const ACTIONS: Dictionary[StringName, Array] = {
	&"steer_left": [KEY_A, KEY_LEFT],
	&"steer_right": [KEY_D, KEY_RIGHT],
	&"accelerate": [KEY_W, KEY_UP],
	&"brake": [KEY_S, KEY_DOWN],
	&"clutch": [KEY_SHIFT],
	&"gear_down": [KEY_Q],
	&"gear_up": [KEY_E],
	&"indicate_left": [KEY_Z],
	&"indicate_right": [KEY_C],
	&"check_mirrors": [KEY_X],
	&"look_left": [KEY_1],
	&"look_right": [KEY_3],
	&"pause": [KEY_ESCAPE],
}


func _ready() -> void:
	for action: StringName in ACTIONS:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		for keycode: Key in ACTIONS[action]:
			var event := InputEventKey.new()
			event.physical_keycode = keycode
			InputMap.action_add_event(action, event)
