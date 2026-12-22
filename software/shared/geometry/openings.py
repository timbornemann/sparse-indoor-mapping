import math

from software.shared.geometry.floor_plan import _check_id
from software.shared.geometry.segment import point_along_segment
from software.shared.geometry.tolerance import LENGTH_TOLERANCE, points_close
from software.shared.geometry.walls import build_walls, get_wall_key, get_wall_length


def _check_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} muss eine Zahl sein.")
    if not math.isfinite(value):
        raise ValueError(f"{label} muss endlich sein.")


def _wall_key(point_ids):
    if not isinstance(point_ids, (list, tuple)) or len(point_ids) != 2:
        raise ValueError("Wand braucht zwei Punkt-IDs.")
    return get_wall_key(point_ids[0], point_ids[1])


class Opening:
    """position misst die Türmitte in Metern ab der kleineren Punkt-ID."""

    def __init__(self, opening_id, wall_key, position, width, is_open=True):
        self.opening_id = opening_id
        self.wall_key = _wall_key(wall_key)
        self.position = position
        self.width = width
        self.is_open = is_open

    def get_interval(self):
        half_width = self.width / 2
        return self.position - half_width, self.position + half_width


class WallSegment:
    def __init__(self, start, end, wall_id):
        self.start = start
        self.end = end
        self.wall_id = wall_id

    def length(self):
        return self.start.distance_to(self.end)


def _check_clearance(min_clearance):
    _check_number(min_clearance, "Der Mindestabstand")
    if min_clearance < 0:
        raise ValueError("Mindestabstand darf nicht negativ sein.")


def _check_geometry(plan, opening, min_clearance, walls):
    _check_id(opening.opening_id, "Die Öffnungs-ID")
    _check_number(opening.position, "Die Position")
    _check_number(opening.width, "Die Breite")
    if opening.width <= LENGTH_TOLERANCE:
        raise ValueError("Öffnung zu schmal.")
    if not isinstance(opening.is_open, bool):
        raise ValueError("is_open muss bool sein.")

    key = _wall_key(opening.wall_key)
    if key != opening.wall_key or key not in walls:
        raise ValueError(f"Wandabschnitt {key} fehlt.")

    length = get_wall_length(plan, walls[key])
    start, end = opening.get_interval()
    if start < min_clearance - LENGTH_TOLERANCE or end > length - min_clearance + LENGTH_TOLERANCE:
        raise ValueError(f"Öffnung {opening.opening_id} passt nicht in die Wand.")


def _check_overlap(first, second):
    start_a, end_a = first.get_interval()
    start_b, end_b = second.get_interval()
    overlap = min(end_a, end_b) - max(start_a, start_b)
    if overlap > LENGTH_TOLERANCE:
        raise ValueError(f"Öffnungen {first.opening_id} und {second.opening_id} überlappen sich.")


def validate_opening(plan, opening, min_clearance=0.0):
    walls = build_walls(plan)
    _check_clearance(min_clearance)
    _check_geometry(plan, opening, min_clearance, walls)
    for other in plan.openings.values():
        if other is not opening and other.wall_key == opening.wall_key:
            _check_overlap(opening, other)


def add_opening(plan, opening_id, wall_key, position, width, is_open=True, min_clearance=0.0):
    _check_id(opening_id, "Die Öffnungs-ID")
    if opening_id in plan.openings:
        raise ValueError(f"Öffnungs-ID {opening_id} schon vergeben.")

    opening = Opening(opening_id, wall_key, position, width, is_open)
    validate_opening(plan, opening, min_clearance)
    plan.openings[opening_id] = opening


def get_opening_points(plan, opening):
    start_id, end_id = opening.wall_key
    start = plan.get_point(start_id)
    end = plan.get_point(end_id)
    first, last = opening.get_interval()
    return point_along_segment(start, end, first), point_along_segment(start, end, last)


def get_openings_by_wall(plan, walls, min_clearance=0.0):
    _check_clearance(min_clearance)
    by_wall = {}
    for key in walls:
        by_wall[key] = []

    order = []
    for opening_id in plan.openings:
        opening = plan.openings[opening_id]
        if not isinstance(opening, Opening) or opening.opening_id != opening_id:
            raise ValueError(f"Ungültige Öffnung {opening_id}.")
        _check_geometry(plan, opening, min_clearance, walls)
        order.append((opening.position, opening_id))

    order.sort()
    for position, opening_id in order:
        opening = plan.openings[opening_id]
        same_wall = by_wall[opening.wall_key]
        if same_wall:
            _check_overlap(same_wall[-1], opening)
        same_wall.append(opening)
    return by_wall


# Für den Sensor unterbrechen nur offene Türen die Wand.
def _remaining_segments(plan, wall, openings):
    segments = []
    start = plan.get_point(wall.start_id)
    end = plan.get_point(wall.end_id)

    for opening in openings:
        if not opening.is_open:
            continue
        left, right = get_opening_points(plan, opening)
        if not points_close(start, left):
            segments.append(WallSegment(start, left, wall.wall_id))
        start = right

    if not points_close(start, end):
        segments.append(WallSegment(start, end, wall.wall_id))
    return segments


def build_measurement_geometry(plan):
    walls = build_walls(plan)
    by_wall = get_openings_by_wall(plan, walls)
    segments = []
    for key in walls:
        segments.extend(_remaining_segments(plan, walls[key], by_wall[key]))
    return segments


def get_connections(plan):
    walls = build_walls(plan)
    by_wall = get_openings_by_wall(plan, walls)
    connections = []
    for key in walls:
        wall = walls[key]
        if wall.is_interior():
            pair = tuple(wall.room_ids)
            for opening in by_wall[key]:
                if opening.is_open and pair not in connections:
                    connections.append(pair)
    return sorted(connections)
