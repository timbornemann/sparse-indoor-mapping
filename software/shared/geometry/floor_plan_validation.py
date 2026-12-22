import math

from software.shared.geometry.floor_plan import FloorPlan, Room
from software.shared.geometry.openings import get_connections, get_openings_by_wall
from software.shared.geometry.polygon import PolygonPosition, point_in_polygon, signed_area
from software.shared.geometry.segment import IntersectionKind, segment_intersection
from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE
from software.shared.geometry.walls import build_walls, get_room_edges, get_wall_length


def _check_minimum(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} muss eine Zahl sein.")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{label} muss endlich und ≥ 0 sein.")


def _check_base_data(plan):
    if not isinstance(plan, FloorPlan):
        raise ValueError("Grundriss muss ein FloorPlan sein.")
    for entries in (plan.points, plan.rooms, plan.openings):
        if not isinstance(entries, dict):
            raise ValueError("Punkte, Räume und Öffnungen als dict angeben.")
    if not plan.rooms:
        raise ValueError("Grundriss hat keine Räume.")

    checked = FloorPlan(plan.floor_plan_id)
    for point_id, point in plan.points.items():
        checked.add_point(point_id, point)

    for room_id, room in plan.rooms.items():
        if not isinstance(room, Room) or room.room_id != room_id:
            raise ValueError(f"Ungültiger Raum {room_id}.")
        checked.add_room(room_id, room.point_ids, room.name)
        area = signed_area(plan.get_room_points(room_id))
        if not math.isfinite(area) or area <= AREA_TOLERANCE:
            raise ValueError(f"Fläche oder Punktreihenfolge in Raum {room_id} ungültig.")


def _edges_cross(plan, edges_a, edges_b):
    for a, b in edges_a:
        for c, d in edges_b:
            if a in (c, d) or b in (c, d):
                continue
            start_a = plan.get_point(a)
            end_a = plan.get_point(b)
            start_b = plan.get_point(c)
            end_b = plan.get_point(d)
            result = segment_intersection(start_a, end_a, start_b, end_b)
            if result.kind != IntersectionKind.NONE:
                return True
    return False


def _edge_inside_room(plan, edges, other_points):
    for start_id, end_id in edges:
        start = plan.get_point(start_id)
        end = plan.get_point(end_id)
        middle = start + (end - start) / 2

        if point_in_polygon(start, other_points) == PolygonPosition.INSIDE:
            return True
        if point_in_polygon(middle, other_points) == PolygonPosition.INSIDE:
            return True
    return False


def _find_overlaps(plan):
    errors = []
    room_ids = list(plan.rooms)
    edges = {}
    points = {}
    bounds = {}
    for room_id in room_ids:
        edges[room_id] = get_room_edges(plan, room_id)
        points[room_id] = plan.get_room_points(room_id)
        xs = [point.x for point in points[room_id]]
        ys = [point.y for point in points[room_id]]
        bounds[room_id] = (min(xs), min(ys), max(xs), max(ys))

    for first in range(len(room_ids)):
        for second in range(first + 1, len(room_ids)):
            a = room_ids[first]
            b = room_ids[second]
            left_a, bottom_a, right_a, top_a = bounds[a]
            left_b, bottom_b, right_b, top_b = bounds[b]
            if right_a <= left_b or right_b <= left_a or top_a <= bottom_b or top_b <= bottom_a:
                continue
            if _edges_cross(plan, edges[a], edges[b]):
                errors.append(f"Wände von {a} und {b} kreuzen sich.")
            elif _edge_inside_room(plan, edges[a], points[b]):
                errors.append(f"Räume {a} und {b} überlappen sich.")
            elif _edge_inside_room(plan, edges[b], points[a]):
                errors.append(f"Räume {a} und {b} überlappen sich.")
    return errors


def get_reachable_rooms(plan, start_id):
    plan.get_room(start_id)
    connections = get_connections(plan)
    reached = [start_id]
    pending = [start_id]

    while pending:
        current = pending.pop()
        for first, second in connections:
            if current == first:
                neighbor = second
            elif current == second:
                neighbor = first
            else:
                continue

            if neighbor not in reached:
                reached.append(neighbor)
                pending.append(neighbor)
    return sorted(reached)


def validate_floor_plan(plan, require_connected=False, min_clearance=0.0,
                        min_wall_length=0.0, min_room_area=0.0):
    errors = []
    try:
        if not isinstance(require_connected, bool):
            raise ValueError("require_connected muss bool sein.")
        _check_minimum(min_wall_length, "Die Mindestlänge")
        _check_minimum(min_room_area, "Die Mindestfläche")
        _check_base_data(plan)
        walls = build_walls(plan)
        errors.extend(_find_overlaps(plan))

        for room_id in plan.rooms:
            if plan.get_room_area(room_id) < min_room_area - AREA_TOLERANCE:
                errors.append(f"Raum {room_id} zu klein (Mindestfläche {min_room_area} m²).")
        for wall in walls.values():
            if get_wall_length(plan, wall) < min_wall_length - LENGTH_TOLERANCE:
                errors.append(f"Wand {wall.wall_id} zu kurz (Mindestlänge {min_wall_length} m).")

        get_openings_by_wall(plan, walls, min_clearance)
        if require_connected:
            start = list(plan.rooms)[0]
            reached = get_reachable_rooms(plan, start)
            for room_id in plan.rooms:
                if room_id not in reached:
                    errors.append(f"Raum {room_id} von {start} aus nicht erreichbar.")

    except ValueError as error:
        errors.append(str(error))
    return errors


def require_valid_floor_plan(plan):
    errors = validate_floor_plan(plan)
    if errors:
        raise ValueError("\n".join(errors))
