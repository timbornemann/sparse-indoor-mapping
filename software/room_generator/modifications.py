import math

from software.room_generator.transformations import create_variant, record_modification
from software.shared.geometry.polygon import CornerType, corner_type
from software.shared.geometry.segment import point_along_segment
from software.shared.geometry.tolerance import (
    ANGLE_TOLERANCE, AREA_TOLERANCE, LENGTH_TOLERANCE, is_perpendicular, points_close,
)
from software.shared.geometry.walls import get_points_on_wall, get_wall_key


def _check_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} muss eine endliche Zahl sein.")


def _minimum_length(plan, min_wall_length):
    _check_number(min_wall_length, "Mindestwandlänge")
    if min_wall_length < 0:
        raise ValueError("Mindestwandlänge darf nicht negativ sein.")
    limits = plan.generation_parameters.get("limits", {})
    return max(min_wall_length, limits.get("min_wall_length", 0))


def get_neighbor_points(plan, room_id, point_id):
    ids = plan.get_room(room_id).point_ids
    if point_id not in ids:
        raise ValueError(f"Punkt {point_id} fehlt in Raum {room_id}.")
    index = ids.index(point_id)
    previous = ids[index - 1]
    following = ids[(index + 1) % len(ids)]
    return previous, following


def _check_edge(plan, start_id, end_id):
    if len(get_points_on_wall(plan, start_id, end_id)) > 2:
        raise ValueError(f"Wand {start_id}–{end_id} hat einen Zwischenpunkt.")

    key = get_wall_key(start_id, end_id)
    for opening in plan.openings.values():
        if opening.wall_key == key:
            raise ValueError(f"Wand {key} hat Öffnung {opening.opening_id}.")


def calculate_chamfer_points(previous, corner, following, distance_before, distance_after):
    if corner_type(previous, corner, following) != CornerType.CONVEX:
        raise ValueError("Ecke ist nicht konvex.")

    _check_number(distance_before, "Erster Abstand")
    _check_number(distance_after, "Zweiter Abstand")
    if min(distance_before, distance_after) <= LENGTH_TOLERANCE:
        raise ValueError("Abstand zu klein.")
    if distance_before >= corner.distance_to(previous) - LENGTH_TOLERANCE:
        raise ValueError("Erster Abstand zu groß.")
    if distance_after >= corner.distance_to(following) - LENGTH_TOLERANCE:
        raise ValueError("Zweiter Abstand zu groß.")

    first = point_along_segment(corner, previous, distance_before)
    second = point_along_segment(corner, following, distance_after)
    return first, second


def _next_point_number(plan):
    highest = 0
    for point_id in plan.points:
        if point_id.startswith("P") and point_id[1:].isdecimal():
            highest = max(highest, int(point_id[1:]))
    return highest + 1


def chamfer_corner(plan, room_id, point_id, distance_before, distance_after,
                   floor_plan_id, min_wall_length=0):
    variant = create_variant(plan, floor_plan_id)
    if len(plan.rooms) != 1:
        raise ValueError("Abschrägen nur für Einzelräume.")
    minimum = _minimum_length(plan, min_wall_length)
    before_id, after_id = get_neighbor_points(plan, room_id, point_id)
    _check_edge(plan, before_id, point_id)
    _check_edge(plan, point_id, after_id)

    previous = plan.get_point(before_id)
    corner = plan.get_point(point_id)
    following = plan.get_point(after_id)
    first, second = calculate_chamfer_points(
        previous, corner, following, distance_before, distance_after
    )
    shortest = min(previous.distance_to(first), first.distance_to(second),
                   second.distance_to(following))
    if shortest < minimum - LENGTH_TOLERANCE:
        raise ValueError(f"Wand an Ecke {point_id} kürzer als {minimum} m.")

    number = _next_point_number(plan)
    first_id = f"P{number:03d}"
    second_id = f"P{number + 1:03d}"
    variant.add_point(first_id, first)
    variant.add_point(second_id, second)
    del variant.points[point_id]

    ids = variant.get_room(room_id).point_ids
    index = ids.index(point_id)
    ids[index] = first_id
    ids.insert(index + 1, second_id)

    variant.metadata["room_class"] = "D"
    record_modification(variant, {
        "type": "chamfer", "room_id": room_id, "point_id": point_id,
        "distance_before": distance_before, "distance_after": distance_after,
        "new_point_ids": [first_id, second_id], "min_wall_length": minimum,
    })
    return variant


# Gegenläufige Verschiebungen halten die Wandmitte fest.
def calculate_tilted_wall_points(start, end, angle_deg):
    _check_number(angle_deg, "Neigungswinkel")
    if abs(angle_deg) >= 90:
        raise ValueError("Neigungswinkel muss zwischen -90° und 90° liegen.")
    if points_close(start, end):
        raise ValueError("Wand zum Neigen zu kurz.")

    direction = end - start
    normal = direction.normalized().perpendicular()
    half_length = direction.length() / 2
    distance = half_length * math.tan(math.radians(angle_deg))

    new_start = start - normal * distance
    new_end = end + normal * distance
    return new_start, new_end


def _wall_points(plan, wall_key):
    if len(plan.rooms) != 1:
        raise ValueError("Neigen nur für Einzelräume.")
    if not isinstance(wall_key, (list, tuple)) or len(wall_key) != 2:
        raise ValueError("Wand braucht zwei Punkt-IDs.")
    start_id, end_id = get_wall_key(wall_key[0], wall_key[1])
    room_id = list(plan.rooms)[0]
    left, right = get_neighbor_points(plan, room_id, start_id)
    if left == end_id:
        start_id, end_id = end_id, start_id
    elif right != end_id:
        raise ValueError(f"Keine Wand zwischen {start_id} und {end_id}.")

    previous_id, unused = get_neighbor_points(plan, room_id, start_id)
    unused, following_id = get_neighbor_points(plan, room_id, end_id)
    _check_edge(plan, previous_id, start_id)
    _check_edge(plan, start_id, end_id)
    _check_edge(plan, end_id, following_id)

    previous = plan.get_point(previous_id)
    start = plan.get_point(start_id)
    end = plan.get_point(end_id)
    following = plan.get_point(following_id)
    direction = end - start
    if not is_perpendicular(start - previous, direction) or not is_perpendicular(direction, following - end):
        raise ValueError(f"Nachbarwände stehen nicht senkrecht zu {wall_key}.")
    return previous, start_id, end_id, following


def get_available_tilt_range(plan, wall_key, min_wall_length=0):
    previous, start_id, end_id, following = _wall_points(plan, wall_key)
    start = plan.get_point(start_id)
    end = plan.get_point(end_id)
    direction = end - start
    normal = direction.normalized().perpendicular()
    minimum = _minimum_length(plan, min_wall_length)

    low = -90
    high = 90
    for neighbor in (start - previous, following - end):
        space = neighbor.length() - minimum
        if space < -LENGTH_TOLERANCE:
            raise ValueError("Nachbarwand unter Mindestlänge.")
        limit = math.degrees(math.atan(2 * max(space, 0) / direction.length()))
        if neighbor.dot(normal) > 0:
            high = min(high, limit)
        else:
            low = max(low, -limit)
    return low, high


def _check_neighbor(old_vector, new_vector, minimum, wall_key):
    if old_vector.dot(new_vector) <= 0 or new_vector.length() <= LENGTH_TOLERANCE:
        raise ValueError(f"Neigung von Wand {wall_key} zu groß.")
    if new_vector.length() < minimum - LENGTH_TOLERANCE:
        raise ValueError(f"Nachbarwand von {wall_key} unter Mindestlänge ({minimum} m).")


def tilt_wall(plan, wall_key, angle_deg, floor_plan_id, min_wall_length=0):
    variant = create_variant(plan, floor_plan_id)
    minimum = _minimum_length(plan, min_wall_length)
    previous, start_id, end_id, following = _wall_points(plan, wall_key)
    start = plan.get_point(start_id)
    end = plan.get_point(end_id)
    new_start, new_end = calculate_tilted_wall_points(start, end, angle_deg)

    _check_neighbor(start - previous, new_start - previous, minimum, wall_key)
    _check_neighbor(following - end, following - new_end, minimum, wall_key)
    if new_start.distance_to(new_end) < minimum - LENGTH_TOLERANCE:
        raise ValueError(f"Wand {wall_key} kürzer als {minimum} m.")

    variant.points[start_id] = new_start
    variant.points[end_id] = new_end
    if abs(variant.get_total_area() - plan.get_total_area()) > AREA_TOLERANCE:
        raise ValueError(f"Neigung von Wand {wall_key} ändert die Fläche.")
    if not points_close((start + end) / 2, (new_start + new_end) / 2):
        raise ValueError(f"Mittelpunkt von Wand {wall_key} verschoben.")
    angle = (end - start).angle_to(new_end - new_start)
    if abs(angle - math.radians(angle_deg)) > ANGLE_TOLERANCE:
        raise ValueError("Neigungswinkel nicht erreicht.")

    if abs(angle) > ANGLE_TOLERANCE:
        variant.metadata["room_class"] = "D"
    record_modification(variant, {
        "type": "wall_tilt", "wall_key": [start_id, end_id], "angle_deg": angle_deg,
        "pivot": "midpoint", "min_wall_length": minimum,
    })
    return variant
