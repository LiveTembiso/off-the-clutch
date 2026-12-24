# Road markings and traffic signals: the rules every road is drawn from

This game teaches driving, so markings and signals follow the official South African standard, not what looks right.
Every street builder reads its numbers from `tools/road_rules.py`, which mirrors this page. Change both together.

Sources (South African Road Traffic Signs Manual, SARTSM, published by the Department of Transport):

- Volume 1, Chapter 7, Road Markings: https://www.transport.gov.za/wp-content/uploads/2023/02/V1C7.pdf
- Volume 3, Traffic Signal Design: https://www.transport.gov.za/wp-content/uploads/2023/02/V3-Part-1A.pdf
- Volume 3, Chapter 16 (signal faces, backboards, posts): https://www.sartsma.co.za/_files/ugd/04fece_ef8ee578221a45a3902a61250eea408f.pdf
- National Road Traffic Regulations, manner of display of a traffic signal:
  https://www.acts.co.za/national-road/r225_287a__manner_of_display_o

Section numbers are given so each rule can be checked. Anything marked **not verified** was not found in the
sources read on 24 December 2026 and must be checked before it is relied on.

## Colours

- White: lines between and across traffic (centre lines, lane lines, stop lines, crossings).
- Yellow: the left edge line, mandatory lane arrows, box junctions, no-parking lines.
- Red: no-stopping lines.

## Lines along the road

| Code | Name | What it is | Numbers | Section |
|---|---|---|---|---|
| WM3 | Dividing line | Broken white, between opposing traffic only | 100 mm wide, line to gap 1:2. Urban: 3 m line, 6 m gap (9 m module). Rural: 4 m and 8 m. On multi-lane roads: 150 mm wide, 1:1 | 7.3.3 |
| RM1 | No overtaking line | One solid white line between opposing traffic | 100 mm minimum. Before a signalled stop line, urban: 9 m minimum, 18 m preferred, 27 m on multi-lane roads | 7.2.5; Vol 3 Table 5.1 |
| RM2 | No crossing line | Two solid white lines between opposing traffic | Each 100 mm minimum, at least 50 mm apart | 7.2.6 |
| GM1 | Lane line | Broken white, between lanes going the same way | 100 mm wide. Urban standard: 1.5 m line, 3 m gap. Lanes never narrower than 2.75 m. Needed when one direction is 6.8 m wide or more | 7.4.1 |
| RM3 | Channelising line | Solid white between same-direction lanes; do not cross | 200 mm; 150 mm beside a lane line; 100 mm as a stacking line. Urban turn lanes: 18 m of close-spaced lane line, then 9 m solid | 7.2.7, 7.4.1 |
| RM4.1 | Left edge line | Solid yellow at the left edge | 100 mm minimum. With no surfaced shoulder, 150 mm in from the edge. Not on the right of one-way roads. Stops across ramps and side roads | 7.2.8 |
| RM4.2 | Right edge line | Solid white at the right edge | 100 mm minimum. Not needed beside a kerbed urban median | 7.2.8 |
| WM2 | Continuity line | Broken white, wide | 200 mm minimum. Continues an edge line across a slip road or turn lane | 7.3.2 |
| RM12 | No stopping | Red, along the kerb | Solid 150 mm for all day; broken 100 mm for set hours. 150 mm to 2.5 m from the kerb | 7.2.16 |
| RM13 | No parking | Yellow, along the kerb | Solid 100 mm for all day; broken for set hours | 7.2.17 |

## Lines across the road

| Code | Name | What it is | Numbers | Section |
|---|---|---|---|---|
| RTM1 | Stop line | Solid white | 300 mm minimum in town (500 mm elsewhere). Covers the whole approach: on a two-way road from the left edge to the centre line, on a one-way road kerb to kerb. At least 1 m before crossing lines at a junction, 3 m at a mid-block crossing. Between 1.2 m and 15 m back from the edge of the road being crossed | 7.2.1; Vol 3 Table 5.1 |
| RTM2 | Yield line | Broken white | 300 mm wide in town, 600 mm line and 300 mm gap. At least 3 m (better 6 m) before a crossing | 7.2.2 |
| RTM3 | Pedestrian crossing lines | Two solid white lines, used at traffic signals | Each 100 mm wide, 2.4 m apart at least, 3 m preferred, 5 m at most. Right across the road. Always after a stop line | 7.2.3; Vol 3 4.6.8 |
| RTM4 | Block pedestrian crossing | White blocks, used where there are no signals | Blocks 2.4 m to 3 m long, 600 mm wide, 600 mm apart | 7.2.4 |
| RM11 | Zig-zag zone lines | Replace the lane and edge lines before a crossing with no signals | 100 mm, 2 m line, 150 mm gap. No parking within 30 m | 7.2.15 |

## Stop lines and side roads

A stop line is always **before** the junction it protects. Where a side road opens onto the street between a
stop line and its crossing or signal, the stop line moves back to before that side road, 2 m from its edge
(the manual allows 1.2 m to 15 m, section 7.2.1). A vehicle must never be made to wait across the mouth of a
side road. `tools/import_street.py` works this out for every signal and `tests/test_street.gd` fails if the
car ever waits inside a junction.

On Somerset Road this moved the town-bound stop line at the pedestrian signal from 4.5 m to 12.5 m before the
crossing, because a side road joins on the left just before it.

## Arrows and boxes

- RM8 mandatory lane arrows are yellow, 2.5 m to 4 m long at 50 to 60 km/h, about 1 m before the stop line (7.2.12).
- Each RM8 needs at least one white WM7 arrow at least 25 m earlier (7.3.7).
- RM10 box junctions are yellow and are not used at signals (7.2.14).

## Traffic signals

South African order on a signal face, top to bottom: red, yellow, green. Sequence: green, yellow, red, green.
There is no red-and-yellow together.

**Each approach to a signalled junction** (Vol 3, 3.9.1 and 3.12):

- At least two faces on the far side of the stop line, 6 m or more beyond it (10 m or more preferred).
- Those two faces are 3 m to 20 m apart (16 m or less preferred). Wider than that needs an overhead face.
- At least one face on the near side, within 3 m of the stop line.
- The left-hand face stands no more than 2 m left of the road edge.

**Mid-block signalled pedestrian crossing** (Vol 3, 4.6):

- Two faces per approach on the far side of the stop line, same spacing rules. A near-side face is recommended.
- Stop line 3 m before the crossing lines. Crossing 3 m wide (2.4 m to 5 m).
- Pedestrian faces show a red man directly above a green man, with a push button about 1.1 m up.

**Posts and faces** (Vol 3, 3.12 and Chapter 16):

- Posts stand at least 0.5 m back from the road edge, 1.0 m preferred.
- The lowest (green) light is 2.3 m to 3 m above the ground. Overhead faces clear the road by 5.2 m.
- Every vehicle face has a black backboard, normally 500 mm wide with a 50 mm white border.
- Posts are golden yellow.
- Lens size: **not verified** (the game uses 200 mm).

## Not yet verified

- The table of exact no-overtaking lengths (Chapter 7, Table 7.5) was unreadable; the lengths above come from
  Volume 3 Table 5.1.
- Whether a kerbed urban street must have the yellow left edge line. The game draws it, 150 mm in from the kerb.
- Whether a four-lane undivided urban road should carry a broken dividing line or a double no-crossing line
  between junctions. The game uses the multi-lane dividing line (150 mm, 1:1) with a solid no-overtaking line
  for 27 m before each stop line.
- Parking bay markings (RM6, RM7), painted islands (RM5) and guide lines through junctions (GM2: 100 mm,
  500 mm line, 1.5 m gap) are not drawn yet.
- What is actually painted on each real street. OpenStreetMap does not record markings; check street photos.
