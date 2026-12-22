import math

from software.shared.geometry.openings import build_measurement_geometry
from software.shared.geometry.polygon import PolygonPosition, point_in_polygon
from software.shared.geometry.segment import distance_to_segment
from software.shared.geometry.tolerance import LENGTH_TOLERANCE
from software.shared.geometry.vector import Vector2


class Pose:
    def __init__(self, position, yaw_deg=0):
        if not isinstance(position, Vector2):
            raise ValueError("Ungültige Sensorposition.")
        if isinstance(yaw_deg, bool) or not isinstance(yaw_deg, (int, float)):
            raise ValueError("Ungültiger Winkel.")
        if not math.isfinite(yaw_deg):
            raise ValueError("Ungültiger Winkel.")

        self.position = position
        self.yaw_deg = yaw_deg


def is_valid_position(plan, position, segments=None):
    if not isinstance(position, Vector2):
        return False

    inside = False
    boundary_count = 0
    for room_id in plan.rooms:
        points = plan.get_room_points(room_id)
        location = point_in_polygon(position, points)
        if location == PolygonPosition.INSIDE:
            inside = True
        elif location == PolygonPosition.BOUNDARY:
            boundary_count += 1

    # In einer offenen Tür liegt der Sensor auf beiden Raumgrenzen.
    if not inside and boundary_count < 2:
        return False

    if segments is None:
        segments = build_measurement_geometry(plan)
    for segment in segments:
        distance = distance_to_segment(position, segment.start, segment.end)
        if distance <= LENGTH_TOLERANCE:
            return False

    return True
