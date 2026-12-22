import copy
import math

from software.room_generator.modifications import (
    calculate_chamfer_points, calculate_tilted_wall_points, get_neighbor_points, _next_point_number,
)
from software.shared.geometry.floor_plan_validation import require_valid_floor_plan
from software.shared.geometry.tolerance import ANGLE_TOLERANCE, AREA_TOLERANCE, is_perpendicular
from software.shared.geometry.walls import build_walls, get_room_edges, get_wall_key


def _before_doors(plan):
    if plan.openings:
        raise ValueError("Plan hat bereits Öffnungen.")
    require_valid_floor_plan(plan)


def _record(result, change):
    require_valid_floor_plan(result)
    history = result.generation_parameters.setdefault("modifications", [])
    history.append(change)
    if change["type"] == "chamfer" or abs(math.radians(change["angle_deg"])) > ANGLE_TOLERANCE:
        result.metadata["room_class"] = "E"
    return result


def chamfer_outer_corner(plan, room_id, point_id, distance_before, distance_after):
    _before_doors(plan)
    previous, following = get_neighbor_points(plan, room_id, point_id)
    walls = build_walls(plan)
    for neighbor in (previous, following):
        key = get_wall_key(neighbor, point_id)
        if key not in walls or not walls[key].is_exterior():
            raise ValueError("Zwei ungeteilte Außenwände nötig.")
    for wall in walls.values():
        if point_id in (wall.start_id, wall.end_id) and wall.room_ids != [room_id]:
            raise ValueError("Ecke gehört zu mehreren Räumen.")

    first, second = calculate_chamfer_points(
        plan.get_point(previous), plan.get_point(point_id), plan.get_point(following),
        distance_before, distance_after,
    )
    result = copy.deepcopy(plan)
    number = _next_point_number(plan)
    first_id = f"P{number:03d}"
    second_id = f"P{number + 1:03d}"
    result.add_point(first_id, first)
    result.add_point(second_id, second)
    del result.points[point_id]
    ids = result.get_room(room_id).point_ids
    index = ids.index(point_id)
    ids[index] = first_id
    ids.insert(index + 1, second_id)
    if result.get_room_area(room_id) >= plan.get_room_area(room_id):
        raise ValueError("Nur Außenecken abschrägen.")
    return _record(result, {
        "type": "chamfer", "room_id": room_id, "point_id": point_id,
        "distance_before": distance_before, "distance_after": distance_after,
        "new_point_ids": [first_id, second_id],
    })


def _check_slide(plan, result, room_id, start_id, end_id):
    ids = plan.get_room(room_id).point_ids
    if start_id not in ids or end_id not in ids:
        raise ValueError("Wand endet an einer T-Verbindung.")
    direction = plan.get_point(end_id) - plan.get_point(start_id)
    for first, last in get_room_edges(plan, room_id):
        if get_wall_key(first, last) == get_wall_key(start_id, end_id):
            continue
        if first in (start_id, end_id) or last in (start_id, end_id):
            before = plan.get_point(last) - plan.get_point(first)
            after = result.get_point(last) - result.get_point(first)
            if not is_perpendicular(before, direction):
                raise ValueError("Nachbarwände nicht senkrecht zur Innenwand.")
            if before.dot(after) <= 0:
                raise ValueError("Neigung zu groß für die Nachbarwand.")


def tilt_interior_wall(plan, wall_key, angle_deg):
    _before_doors(plan)
    if not isinstance(wall_key, (list, tuple)) or len(wall_key) != 2:
        raise ValueError("Zwei Punkt-IDs für die Innenwand nötig.")
    key = get_wall_key(wall_key[0], wall_key[1])
    walls = build_walls(plan)
    if key not in walls or not walls[key].is_interior():
        raise ValueError(f"{key} ist keine Innenwand.")

    start_id, end_id = key
    start = plan.get_point(start_id)
    end = plan.get_point(end_id)
    new_start, new_end = calculate_tilted_wall_points(start, end, angle_deg)
    result = copy.deepcopy(plan)
    result.points[start_id] = new_start
    result.points[end_id] = new_end
    for room_id, room in plan.rooms.items():
        if room_id in walls[key].room_ids:
            _check_slide(plan, result, room_id, start_id, end_id)
        elif start_id in room.point_ids or end_id in room.point_ids:
            raise ValueError("Endpunkt gehört zu einem dritten Raum.")
        if abs(result.get_room_area(room_id) - plan.get_room_area(room_id)) > AREA_TOLERANCE:
            raise ValueError(f"Fläche von {room_id} verändert.")

    after = build_walls(result)
    if walls.keys() != after.keys():
        raise ValueError("Wandaufteilung verändert.")
    for pair in walls:
        if walls[pair].room_ids != after[pair].room_ids:
            raise ValueError("Nachbarräume verändert.")
    actual = (end - start).angle_to(new_end - new_start)
    if abs(actual - math.radians(angle_deg)) > ANGLE_TOLERANCE:
        raise ValueError("Neigungswinkel nicht erreicht.")
    return _record(result, {
        "type": "interior_wall_tilt", "wall_key": list(key), "angle_deg": angle_deg,
        "room_ids": list(walls[key].room_ids), "pivot": "midpoint",
    })


def _choose_tilt(plan, angle, rng, used):
    keys = []
    for key, wall in build_walls(plan).items():
        if wall.is_interior() and key not in used:
            keys.append(key)
    if rng is not None:
        rng.shuffle(keys)
    for key in keys:
        try:
            result = tilt_interior_wall(plan, key, angle)
        except ValueError:
            continue
        used.append(key)
        return result
    raise ValueError(f"Keine passende Innenwand für {angle}°.")


def _choose_corner(plan, candidates, distance, rng):
    if rng is not None:
        rng.shuffle(candidates)
    for room_id, point_id in candidates:
        try:
            result = chamfer_outer_corner(plan, room_id, point_id, distance, distance)
        except ValueError:
            continue
        candidates.remove((room_id, point_id))
        return result
    raise ValueError(f"Keine passende Außenecke für {distance} m.")


def apply_changes(plan, tilts, chamfers, tilt_count, tilt_angle_deg, chamfer_count, chamfer_distance, rng):
    for entries, size in ((tilts, 2), (chamfers, 4)):
        if not isinstance(entries, (list, tuple)):
            raise ValueError("Liste von Änderungen erwartet.")
        for entry in entries:
            if not isinstance(entry, (tuple, list)) or len(entry) != size:
                raise ValueError(f"Pro Änderung {size} Angaben nötig.")
    used = []
    for key, angle in tilts:
        plan = tilt_interior_wall(plan, key, angle)
        used.append(get_wall_key(key[0], key[1]))
    for index in range(tilt_count):
        plan = _choose_tilt(plan, tilt_angle_deg, rng, used)

    candidates = []
    for room_id, room in plan.rooms.items():
        for point_id in room.point_ids:
            candidates.append((room_id, point_id))
    for room_id, point_id, before, after in chamfers:
        plan = chamfer_outer_corner(plan, room_id, point_id, before, after)
        candidates.remove((room_id, point_id))
    for index in range(chamfer_count):
        plan = _choose_corner(plan, candidates, chamfer_distance, rng)
    return plan
