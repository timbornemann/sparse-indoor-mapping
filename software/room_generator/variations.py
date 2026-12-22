import math
import random

from software.room_generator.modifications import chamfer_corner, get_available_tilt_range, tilt_wall
from software.room_generator.parameters import choose_variation_parameters, validate_variation_parameters
from software.room_generator.transformations import create_variant, rotate_floor_plan
from software.shared.geometry.tolerance import ANGLE_TOLERANCE
from software.shared.geometry.walls import build_walls


def _tilt_random_wall(plan, keys, angle, new_id, rng):
    rng.shuffle(keys)
    tolerance_deg = math.degrees(ANGLE_TOLERANCE)
    reason = "Keine passende Wand."
    for key in keys:
        try:
            low, high = get_available_tilt_range(plan, key)
            if angle < low - tolerance_deg or angle > high + tolerance_deg:
                reason = f"Kein Platz für {angle:g}° an Wand {key}."
                continue
            result = tilt_wall(plan, key, angle, new_id)
        except ValueError as error:
            reason = str(error)
            continue
        keys.remove(key)
        return result
    raise ValueError(reason)


def _cut_random_corner(plan, room_id, ids, distances, new_id, rng):
    rng.shuffle(ids)
    before, after = distances
    reason = "Keine passende Ecke."
    for point_id in ids:
        try:
            result = chamfer_corner(plan, room_id, point_id, before, after, new_id)
        except ValueError as error:
            reason = str(error)
            continue
        ids.remove(point_id)
        return result
    raise ValueError(reason)


def _temporary_id(plan):
    name = plan.floor_plan_id + "-"
    while name in plan.metadata["ancestor_ids"]:
        name += "-"
    return name


def _apply_random_steps(start, values, rng):
    variant = start
    floor_plan_id = start.floor_plan_id
    room_id = list(start.rooms)[0]
    ids = list(start.get_room(room_id).point_ids)
    keys = list(build_walls(start))

    for angle in values["angles_deg"]:
        new_id = _temporary_id(variant)
        variant = _tilt_random_wall(variant, keys, angle, new_id, rng)

    for distances in values["distances"]:
        new_id = _temporary_id(variant)
        variant = _cut_random_corner(variant, room_id, ids, distances, new_id, rng)

    if values["rotation_deg"] != 0:
        variant = rotate_floor_plan(variant, values["rotation_deg"], _temporary_id(variant))

    variant.floor_plan_id = floor_plan_id
    variant.metadata["parent_floor_plan_id"] = start.metadata["parent_floor_plan_id"]
    variant.metadata["ancestor_ids"] = start.metadata["ancestor_ids"].copy()
    return variant


def generate_random_variant(plan, floor_plan_id, options=None, seed=None, max_attempts=100):
    settings = validate_variation_parameters(options, seed, max_attempts)
    rng = random.Random(settings["geometry_seed"])
    ranges = settings["options"]
    start = create_variant(plan, floor_plan_id)
    start.generation_parameters.setdefault("modifications", [])
    if len(plan.rooms) > 1:
        if ranges["tilt_count"][1] > 0 or ranges["chamfer_count"][1] > 0:
            raise ValueError("Mehrraumpläne lassen sich hier nur drehen.")
    room_id = list(plan.rooms)[0]
    corner_count = len(plan.get_room(room_id).point_ids)
    if ranges["tilt_count"][0] > corner_count or ranges["chamfer_count"][0] > corner_count:
        raise ValueError("Zu wenige Wände oder Ecken.")

    for attempt in range(1, max_attempts + 1):
        try:
            values = choose_variation_parameters(settings, rng, corner_count)
            result = _apply_random_steps(start, values, rng)
        except ValueError as error:
            reason = str(error)
            continue

        settings["attempts"] = attempt
        settings["floor_plan_id"] = floor_plan_id
        parameters = result.generation_parameters
        if "random_variations" not in parameters:
            parameters["random_variations"] = []
        parameters["random_variations"].append(settings)
        return result

    raise ValueError(
        f"Versuchslimit erreicht (Anzahl {max_attempts}, Seed {settings['seed']}). {reason}"
    )
