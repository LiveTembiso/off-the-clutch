"""South African road marking and traffic signal numbers, in metres.

Mirrors docs/road_rules.md, which gives the SARTSM section for each one. Change both together.
"""

# Lines along the road
LINE_M = 0.10  # standard line width
MULTI_LANE_DIVIDING_M = 0.15  # WM3 on multi-lane roads
DIVIDING_URBAN = (3.0, 6.0)  # WM3 line, gap
DIVIDING_MULTI_LANE = (4.5, 4.5)  # WM3 on multi-lane roads: 1:1 within the 9 m urban module
LANE_LINE_URBAN = (1.5, 3.0)  # GM1 line, gap
NO_OVERTAKING_BEFORE_STOP_M = 27.0  # RM1 before a signalled stop line on a multi-lane urban road
EDGE_LINE_FROM_EDGE_M = 0.15  # RM4.1 with no surfaced shoulder
MIN_LANE_M = 2.75

# Lines across the road
STOP_LINE_M = 0.30  # RTM1 in town
CROSSING_LINE_M = 0.10  # RTM3
CROSSING_WIDTH_M = 3.0  # between the two RTM3 lines
STOP_BEFORE_CROSSING_MIDBLOCK_M = 3.0
STOP_BEFORE_CROSSING_JUNCTION_M = 1.0
STOP_FROM_CROSS_ROAD_EDGE_M = (1.2, 15.0)

# Traffic signals
FAR_FACE_BEYOND_STOP_M = (6.0, 10.0)  # minimum, preferred
FAR_FACES_APART_M = (3.0, 20.0)
NEAR_FACE_WITHIN_M = 3.0
POST_FROM_ROAD_EDGE_M = (0.5, 1.0)  # minimum, preferred
LEFT_FACE_MAX_FROM_EDGE_M = 2.0
LOWEST_LIGHT_HEIGHT_M = (2.3, 3.0)
BACKBOARD_WIDTH_M = 0.5
BACKBOARD_BORDER_M = 0.05
