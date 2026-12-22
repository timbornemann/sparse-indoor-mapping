from software.shared.geometry.floor_plan import _check_id
from software.shared.geometry.segment import PointPosition, line_coordinates, point_on_segment
from software.shared.geometry.tolerance import LENGTH_TOLERANCE, points_close


def get_wall_key(start_id, end_id):
    _check_id(start_id, "Die erste Punkt-ID")
    _check_id(end_id, "Die zweite Punkt-ID")
    if start_id == end_id:
        raise ValueError("Wandpunkte müssen verschieden sein.")

    if start_id < end_id:
        return start_id, end_id
    return end_id, start_id


class Wall:
    def __init__(self, wall_id, start_id, end_id, room_ids):
        self.wall_id = wall_id
        self.start_id, self.end_id = get_wall_key(start_id, end_id)
        self.room_ids = sorted(room_ids)

    def is_interior(self):
        return len(self.room_ids) == 2

    def is_exterior(self):
        return len(self.room_ids) == 1


def get_points_on_wall(plan, start_id, end_id):
    start = plan.get_point(start_id)
    end = plan.get_point(end_id)
    if points_close(start, end):
        raise ValueError(f"Wand von {start_id} bis {end_id} zu kurz.")

    distances = []
    left = min(start.x, end.x) - LENGTH_TOLERANCE
    right = max(start.x, end.x) + LENGTH_TOLERANCE
    bottom = min(start.y, end.y) - LENGTH_TOLERANCE
    top = max(start.y, end.y) + LENGTH_TOLERANCE
    for point_id, point in plan.points.items():
        if point.x < left or point.x > right or point.y < bottom or point.y > top:
            continue
        if point_on_segment(point, start, end) == PointPosition.INTERIOR:
            distance, height = line_coordinates(point, start, end)
            distances.append((distance, point_id))

    distances.sort()
    point_ids = [start_id]
    for distance, point_id in distances:
        point_ids.append(point_id)
    point_ids.append(end_id)
    return point_ids


def split_wall(plan, start_id, end_id):
    point_ids = get_points_on_wall(plan, start_id, end_id)
    sections = []
    for index in range(len(point_ids) - 1):
        sections.append((point_ids[index], point_ids[index + 1]))
    return sections


# An T-Verbindungen muss auch der Nachbarraum die Wand unterteilen.
def get_room_edges(plan, room_id):
    room = plan.get_room(room_id)
    edges = []
    start_id = room.point_ids[-1]
    for end_id in room.point_ids:
        edges.extend(split_wall(plan, start_id, end_id))
        start_id = end_id
    return edges


def build_walls(plan):
    rooms_by_wall = {}
    first_direction = {}

    for room_id in plan.rooms:
        for start_id, end_id in get_room_edges(plan, room_id):
            key = get_wall_key(start_id, end_id)
            if key not in rooms_by_wall:
                rooms_by_wall[key] = [room_id]
                first_direction[key] = (start_id, end_id)
                continue

            neighbors = rooms_by_wall[key]
            if room_id in neighbors or len(neighbors) >= 2:
                raise ValueError(f"Ungültige Raumzuordnung für Wand {key}.")

            if first_direction[key] == (start_id, end_id):
                raise ValueError(f"{neighbors[0]} und {room_id} liegen auf derselben Seite von Wand {key}.")
            neighbors.append(room_id)

    walls = {}
    for key in sorted(rooms_by_wall):
        start_id, end_id = key
        number = len(walls) + 1
        wall_id = f"W{number:03d}"
        walls[key] = Wall(wall_id, start_id, end_id, rooms_by_wall[key])
    return walls


def get_wall_length(plan, wall):
    start = plan.get_point(wall.start_id)
    end = plan.get_point(wall.end_id)
    return start.distance_to(end)
