import math
from enum import Enum

from software.shared.geometry.tolerance import LENGTH_TOLERANCE, is_parallel, points_close


class PointPosition(Enum):
    OUTSIDE = "outside"
    START = "start"
    END = "end"
    INTERIOR = "interior"


class IntersectionKind(Enum):
    NONE = "none"
    POINT = "point"
    OVERLAP = "overlap"


class IntersectionResult:
    def __init__(self, kind, points):
        self.kind = kind
        self.points = points


def _unit_direction(start, end):
    if points_close(start, end):
        raise ValueError("Strecke zu kurz.")

    direction = end - start
    return direction.normalized()


def line_coordinates(point, start, end):
    """Abstand längs der Geraden und seitlicher Abstand, links positiv."""
    direction = _unit_direction(start, end)
    offset = point - start

    position = offset.dot(direction)
    height = direction.cross(offset)
    return position, height


def point_along_segment(start, end, distance):
    direction = _unit_direction(start, end)
    length = start.distance_to(end)

    if not math.isfinite(distance):
        raise ValueError("Entfernung muss endlich sein.")

    if distance < -LENGTH_TOLERANCE or distance > length + LENGTH_TOLERANCE:
        raise ValueError("Punkt liegt außerhalb der Strecke.")

    if distance <= 0:
        return start
    if distance >= length:
        return end

    return start + direction * distance


def closest_point_on_segment(point, start, end):
    direction = _unit_direction(start, end)
    position_from_start = (point - start).dot(direction)
    if position_from_start <= 0:
        return start

    position_from_end = (point - end).dot(direction)
    if position_from_end >= 0:
        return end

    return start + direction * position_from_start


def distance_to_segment(point, start, end):
    closest = closest_point_on_segment(point, start, end)
    return point.distance_to(closest)


def point_on_segment(point, start, end):
    distance = distance_to_segment(point, start, end)

    if distance > LENGTH_TOLERANCE:
        return PointPosition.OUTSIDE
    if points_close(point, start):
        return PointPosition.START
    if points_close(point, end):
        return PointPosition.END

    return PointPosition.INTERIOR


# Auf derselben Geraden genügt der Vergleich der projizierten Intervalle.
def _overlap_on_line(a, b, c, d):
    direction = _unit_direction(a, b)
    length = a.distance_to(b)

    position_c = (c - a).dot(direction)
    position_d = (d - a).dot(direction)

    if position_c > position_d:
        c, d = d, c
        position_c, position_d = position_d, position_c

    first = a
    start = 0
    if position_c > 0:
        first = c
        start = position_c

    last = b
    end = length
    if position_d < length:
        last = d
        end = position_d

    if end - start > LENGTH_TOLERANCE:
        return IntersectionResult(IntersectionKind.OVERLAP, [first, last])

    if start - end > LENGTH_TOLERANCE:
        return IntersectionResult(IntersectionKind.NONE, [])

    return _endpoint_contact(a, b, c, d)


def _endpoint_contact(a, b, c, d):
    for point in (a, b):
        if distance_to_segment(point, c, d) <= LENGTH_TOLERANCE:
            return IntersectionResult(IntersectionKind.POINT, [point])

    for point in (c, d):
        if distance_to_segment(point, a, b) <= LENGTH_TOLERANCE:
            return IntersectionResult(IntersectionKind.POINT, [point])

    return IntersectionResult(IntersectionKind.NONE, [])


def segment_intersection(a, b, c, d):
    direction_ab = _unit_direction(a, b)
    direction_cd = _unit_direction(c, d)

    height_c = direction_ab.cross(c - a)
    height_d = direction_ab.cross(d - a)

    height_a = direction_cd.cross(a - c)
    height_b = direction_cd.cross(b - c)

    if is_parallel(direction_ab, direction_cd):
        max_distance = max(abs(height_a), abs(height_b), abs(height_c), abs(height_d))
        if max_distance <= LENGTH_TOLERANCE:
            return _overlap_on_line(a, b, c, d)

    crosses_ab = (height_c < 0 < height_d) or (height_d < 0 < height_c)
    crosses_cd = (height_a < 0 < height_b) or (height_b < 0 < height_a)

    if crosses_ab and crosses_cd:
        fraction = height_c / (height_c - height_d)
        intersection = c + (d - c) * fraction
        return IntersectionResult(IntersectionKind.POINT, [intersection])

    return _endpoint_contact(a, b, c, d)
