extends Node
## The player's progress for the current session: money, licence points and career.
## Saving to disk and to an account comes later; keep this the single source of truth.

signal money_changed(rand: int)
signal licence_points_changed(points: int)

const MAX_LICENCE_POINTS := 12

var driver_name: String = ""
var money_rand: int = 0:
	set(value):
		money_rand = value
		money_changed.emit(money_rand)
var licence_points: int = MAX_LICENCE_POINTS:
	set(value):
		licence_points = clampi(value, 0, MAX_LICENCE_POINTS)
		licence_points_changed.emit(licence_points)
var deliveries_done: int = 0


func is_suspended() -> bool:
	return licence_points <= 0
