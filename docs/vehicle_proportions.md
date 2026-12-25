# Vehicle proportions

**Rule.** The game is not aiming for photo-realism, but every vehicle's proportions must be real: body,
glass and cabin must make sense next to a real vehicle of that kind. Proportions come first; detail comes
after. Each vehicle is matched to one real reference vehicle, its published dimensions go into the
`VehicleSpec`, and the model is built from the spec. The vehicle pictures on the design canvas are the
reference for the look, not for the measurements.

## Reference vehicles (published figures, mm)

| Game vehicle | Reference | Length | Width | Height | Wheelbase | Track F/R | Clearance | Kerb mass | Source |
|---|---|---|---|---|---|---|---|---|---|
| City hatch | VW Polo Vivo hatch | 3972 | 1682 | 1462 | 2470 | 1463/1456 | 143 | 1063-1102 kg | VW South Africa spec sheet 2026 |
| Sedan | Toyota Corolla Quest | 4620 | 1775 | 1465 | 2700 | not found | 125 | 1270 kg | Toyota South Africa spec sheet |
| Minibus taxi | Toyota HiAce Ses'fikile 16-seater | 5380 | 1880 | 2285 | 3110 | 1655/1650 | 180 | about 2080 kg | Toyota South Africa spec sheet |
| Light truck | Isuzu NPR 400 | 6635 | 1995 | 2270 | 3815 | not found | 195 | not found | Isuzu South Africa spec sheet |
| City bus | MAN Lion's City 12 | 12185 | 2550 | 3060 | 6005 | not found | not found | not found | MAN data sheet |
| Motorcycle | Honda Ace 125 | 2050 | 751 | 1059 | 1310 | - | 156 | 110 kg | Honda South Africa spec sheet |

Published overhangs: HiAce front 1185; NPR 400 front 1110, rear 1710; Lion's City front 2775, rear 3405.
Tyres: Polo Vivo 185/60 R15 (radius 0.302 m); Corolla Quest 195/65 R15 (0.317 m); HiAce 195 R15C (0.35 m).

## Why these vehicles

Each game vehicle is based on a vehicle people see every day on South African roads. Only the dimensions
and proportions carry over; no maker's badge, name or logo is used.

- City hatch: VW Polo Vivo, South Africa's best-selling passenger car through 2026 (Naamsa monthly figures).
- Minibus taxi: Toyota HiAce Ses'fikile 16-seater, the standard minibus taxi. The model follows Toyota's own
  photographs of it (upright nose with a deep black bumper, high roof, 550 mm side windows) and carries the
  taxi look: a yellow band under the windows and waves in the flag's colours on the sides.
- Light truck: Isuzu NPR 400. Isuzu has led the medium and heavy cab-over truck market for 13 years and the
  NPR 400 is one of its top-selling models. A new N-Series generation was launched in November 2026; the
  figures here are for the outgoing truck, which is what is on the road.
- Sedan (Toyota Corolla Quest), city bus (MAN Lion's City 12) and motorcycle (Honda Ace 125): chosen as
  common examples, but their popularity has not been checked against sales figures yet. Cape Town's own
  bus fleets (Golden Arrow, MyCiTi) should be checked before the bus is finalised.

## Estimated, not published

Spec sheets do not give these. They are estimates from the usual layout of that class of vehicle and must
be replaced when a dimensioned side drawing is found:

- Front/rear overhang split of the hatch (0.82 / 0.68 m) and sedan (0.97 m front); the sedan's track (1.53 m,
  taken from the related Corolla sedan).
- Hatch body: windscreen base 1.24 m from the nose, roof from 1.93 m to 3.62 m, belt line 0.92-0.98 m.
- Hatch cabin: driver's hip point 1.32 m behind the front wheels and about 0.5 m above the road, rear hip
  point 0.37 m ahead of the rear wheels, steering wheel centre 0.98 m behind the front wheels on the right.
- Track, mass and clearance marked "not found" keep the earlier class-typical values in the spec files.

- Sedan, minibus taxi, truck, bus and motorcycle: everything except the published figures in the table
  (pillar, window, door, seat and load-body positions) is estimated the same way.
- The motorcycle's front overhang is taken as its wheel radius.

## State of the models

Minibus taxi: rebuilt on 25 December 2026 with the `vehicle` skill (`runs/minibus_taxi/`). Its windows,
door, stripe, lamps, bumper and nose were measured from one photograph of the real vehicle (front right);
silhouette match 0.92. The rear and the left side (sliding door) have no reference photo yet. The game
copy has not been reduced or exported to `vehicles/minibus_taxi/` yet; the file there is still the old
placeholder. The other five are still placeholders from the quick builder described below.

All six are built by `tools/build_vehicles.py` as proportion models: right size, right wheel positions,
simple detail. The hatch, sedan and minibus taxi have see-through glass and a cabin (seats, dashboard,
steering wheel on the right). The truck and bus have dark windows and no cabin yet. Door mirrors carry a
separate `MirrorGlass` surface on the face the driver looks at. Only the hatch is used in the game so far.
