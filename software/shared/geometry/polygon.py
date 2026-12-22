from enum import Enum

from software.shared.geometry.segment import (
    IntersectionKind,
    PointPosition,
    point_on_segment,
    segment_intersection,
)
from software.shared.geometry.tolerance import AREA_TOLERANCE, is_parallel, points_close


class CornerType(Enum):
    CONVEX = "convex"
    CONCAVE = "concave"
    STRAIGHT = "straight"
    INVALID = "invalid"


class PolygonPosition(Enum):
    OUTSIDE = "outside"
    BOUNDARY = "boundary"
    INSIDE = "inside"


def _check_point_count(points):
    if len(points) < 3:
        raise ValueError("Polygon braucht mindestens 3 Punkte.")


# Der erste Eckpunkt als Ursprung verringert Rundungsfehler bei großen Koordinaten.
def signed_area(points):
    _check_point_count(points)

    origin = points[0]
    double_area = 0

    for index in range(1, len(points) - 1):
        first_side = points[index] - origin
        second_side = points[index + 1] - origin

        double_area += first_side.cross(second_side)

    return double_area / 2


def area(points):
    return abs(signed_area(points))


def corner_type(previous, current, following):
    if points_close(previous, current) or points_close(current, following):
        return CornerType.INVALID

    incoming = current - previous
    outgoing = following - current

    if is_parallel(incoming, outgoing):
        if incoming.dot(outgoing) < 0:
            return CornerType.INVALID
        return CornerType.STRAIGHT

    if incoming.cross(outgoing) > 0:
        return CornerType.CONVEX
    return CornerType.CONCAVE


def point_in_polygon(point, points):
    _check_point_count(points)
    crossings = 0

    for index in range(len(points)):
        start = points[index - 1]
        end = points[index]

        if point_on_segment(point, start, end) != PointPosition.OUTSIDE:
            return PolygonPosition.BOUNDARY

        start_above = start.y > point.y
        end_above = end.y > point.y
        if start_above == end_above:
            continue

        fraction = (point.y - start.y) / (end.y - start.y)
        crossing_x = start.x + fraction * (end.x - start.x)

        if crossing_x > point.x:
            crossings += 1

    if crossings % 2 == 1:
        return PolygonPosition.INSIDE
    return PolygonPosition.OUTSIDE


def is_simple_polygon(points):
    count = len(points)
    if count < 3:
        return False

    if area(points) <= AREA_TOLERANCE:
        return False

    for index in range(count):
        previous = points[index - 1]
        current = points[index]
        following = points[(index + 1) % count]

        if corner_type(previous, current, following) == CornerType.INVALID:
            return False

    for first in range(count):
        a = points[first - 1]
        b = points[first]

        for second in range(first + 2, count):
            if first == 0 and second == count - 1:
                continue

            c = points[second - 1]
            d = points[second]
            result = segment_intersection(a, b, c, d)
            if result.kind != IntersectionKind.NONE:
                return False

    return True
