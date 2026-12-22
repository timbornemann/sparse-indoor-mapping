import random

from software.room_generator.connections import create_room_connections
from software.room_generator.layout import (
    Partition, build_floor_plan, check_room_size, create_corridor_layout, create_layout,
    create_partition, create_regular_layout,
)
from software.room_generator.multi_room_changes import apply_changes
from software.room_generator.multi_room_parameters import (
    check_extensions, choose_door_parameters, choose_layout_parameters, get_multi_room_ranges,
    get_multi_room_seeds, validate_multi_room_parameters,
)
from software.room_generator.subdivision import Rectangle
from software.room_generator.transformations import rotate_floor_plan
from software.shared.geometry.floor_plan_validation import validate_floor_plan
from software.shared.geometry.tolerance import AREA_TOLERANCE
from software.shared.geometry.vector import Vector2


def _room_count(layout, room_count):
    if layout is None:
        if room_count is None:
            return 5
        return room_count
    if isinstance(layout, Partition):
        count = layout.room_count
    elif isinstance(layout, str) and layout.strip():
        count = 1
    else:
        raise ValueError("layout muss eine Partition oder Raum-ID sein.")
    if room_count is not None and (type(room_count) is not int or room_count != count):
        raise ValueError("Raumanzahl passt nicht zum Layout.")
    return count


def _check_room_shape(plan, room_id, limits):
    points = plan.get_room_points(room_id)
    xs = [point.x for point in points]
    ys = [point.y for point in points]
    bounds = Rectangle(Vector2(min(xs), min(ys)), Vector2(max(xs), max(ys)))
    check_room_size(bounds, limits, plan.get_room_area(room_id))


def _check_result(plan, count, area, limits, require_connected, min_clearance):
    if len(plan.rooms) != count:
        raise ValueError("Falsche Raumanzahl.")
    if abs(plan.get_total_area() - area) > AREA_TOLERANCE:
        raise ValueError("Summe der Raumflächen stimmt nicht.")
    if area < limits["min_total_area"] - AREA_TOLERANCE:
        raise ValueError("Gesamtfläche zu klein.")
    maximum = limits["max_room_area"]
    for room_id in plan.rooms:
        if maximum is not None and plan.get_room_area(room_id) > maximum + AREA_TOLERANCE:
            raise ValueError(f"Raum {room_id} größer als {maximum} m².")
    errors = validate_floor_plan(
        plan, require_connected=require_connected, min_clearance=min_clearance,
        min_wall_length=limits["min_wall_length"], min_room_area=limits["min_room_area"],
    )
    if errors:
        raise ValueError("\n".join(errors))


def _rectangle_data(rectangles):
    data = {}
    for name, rect in rectangles.items():
        data[name] = [rect.lower.x, rect.lower.y, rect.upper.x, rect.upper.y]
    return data


# Bei zufälligen Schnitten weicht jeder achte Versuch auf ein regelmäßiges Raster aus.
def _generate_once(width, depth, count, layout, limits, floor_plan_id, layout_rng, attempt, corridor):
    base = Rectangle(Vector2(0, 0), Vector2(width, depth))
    if corridor["width"] is not None:
        method = "corridor"
        rectangles = create_corridor_layout(base, count, corridor["width"], corridor["direction"],
                                            limits, corridor["first_side"])
    elif layout is not None:
        method = "specified"
        rectangles = create_layout(base, layout, limits, layout_rng)
    elif layout_rng is not None and attempt % 8 == 0:
        method = "regular"
        rectangles = create_regular_layout(base, count, limits)
    else:
        method = "recursive"
        tree = create_partition(base, count, limits["min_room_width"], limits["min_room_depth"], layout_rng)
        try:
            rectangles = create_layout(base, tree, limits, layout_rng)
        except ValueError:
            if layout_rng is not None:
                raise
            method = "regular"
            rectangles = create_regular_layout(base, count, limits)
    plan = build_floor_plan(rectangles, floor_plan_id)
    if method == "recursive" and layout_rng is None:
        errors = validate_floor_plan(plan, min_wall_length=limits["min_wall_length"])
        if errors:
            method = "regular"
            rectangles = create_regular_layout(base, count, limits)
            plan = build_floor_plan(rectangles, floor_plan_id)
    if method == "corridor":
        plan.get_room("R001").name = "Flur"
        plan.generation_parameters["corridor"] = corridor.copy()
    plan.generation_parameters["layout_method"] = method
    plan.generation_parameters["rectangles"] = _rectangle_data(rectangles)
    return plan


def _rotate_result(plan, rotation_deg):
    rotated = rotate_floor_plan(plan, rotation_deg, plan.floor_plan_id + "-rotation")
    plan.points = rotated.points
    plan.metadata["reference_angle_deg"] = rotated.metadata["reference_angle_deg"]
    plan.generation_parameters = rotated.generation_parameters


def generate_multi_room_plan(width=10, depth=8, room_count=None, floor_plan_id="FP0500",
                             layout=None, limits=None, door_width=0.9, min_clearance=0.3,
                             extra_connections=0, door_position_mode="centered", position=None,
                             pairs=None, require_connected=True, seed=None, max_attempts=100,
                             layout_mode=None, *,
                             corridor_width=None, corridor_direction="horizontal", first_side=None,
                             tilts=(), chamfers=(), tilt_count=0, tilt_angle_deg=10,
                             chamfer_count=0, chamfer_distance=0.75, rotation_deg=0):
    """Ein Flur zählt als Raum und bekommt die ID R001."""
    check_extensions(
        corridor_width, layout, tilt_count, tilt_angle_deg, chamfer_count, chamfer_distance, rotation_deg,
    )
    corridor = {"width": corridor_width, "direction": corridor_direction, "first_side": first_side}
    room_count = _room_count(layout, room_count)
    ranges = get_multi_room_ranges(width, depth, room_count, door_width, extra_connections)
    random_mode = door_position_mode == "random"
    for low, high in ranges.values():
        if low != high:
            random_mode = True
    if layout_mode is None:
        layout_mode = "random" if seed is not None or random_mode else "fixed"
    if layout_mode not in ("fixed", "random"):
        raise ValueError("layout_mode muss 'fixed' oder 'random' sein.")

    sizes_fixed = True
    for name in ("width", "depth", "room_count"):
        low, high = ranges[name]
        if low != high:
            sizes_fixed = False

    limits = validate_multi_room_parameters(
        ranges["width"][1], ranges["depth"][1], ranges["room_count"][0], limits,
        ranges["door_width"][0], min_clearance, ranges["extra_connections"][0],
        door_position_mode, position, require_connected, seed, max_attempts,
        check_space=sizes_fixed and corridor_width is None,
    )
    random_mode = random_mode or layout_mode == "random"
    if random_mode and seed is None:
        seed = random.SystemRandom().getrandbits(64)

    seeds = {}
    dimensions_rng = layout_rng = connection_rng = door_rng = None
    change_rng = None
    if seed is not None:
        seeds = get_multi_room_seeds(seed)
        dimensions_rng = random.Random(seeds["dimensions"])
        door_rng = random.Random(seeds["doors"])
        if layout_mode == "random":
            layout_rng = random.Random(seeds["layout"])
            connection_rng = random.Random(seeds["connections"])
            change_rng = random.Random(seeds["changes"])
        elif ranges["extra_connections"][0] != ranges["extra_connections"][1]:
            connection_rng = random.Random(seeds["connections"])

    failures = {}
    for attempt in range(1, max_attempts + 1):
        try:
            w, h, count = choose_layout_parameters(ranges, limits, dimensions_rng, corridor_width is not None)
            plan = _generate_once(w, h, count, layout, limits, floor_plan_id,
                                  layout_rng, attempt, corridor)
            if abs(plan.get_total_area() - w * h) > AREA_TOLERANCE:
                raise ValueError("Aufteilung deckt die Fläche nicht ab.")
            if tilts or chamfers or tilt_count or chamfer_count:
                plan = apply_changes(plan, tilts, chamfers, tilt_count, tilt_angle_deg,
                                     chamfer_count, chamfer_distance, change_rng)
                for room_id in plan.rooms:
                    if corridor_width is None or room_id != "R001":
                        _check_room_shape(plan, room_id, limits)
            expected_area = plan.get_total_area()

            selected = pairs
            if corridor_width is not None and pairs is None and require_connected:
                selected = []
                for room_id in sorted(plan.rooms):
                    if room_id != "R001":
                        selected.append(("R001", room_id))
            doors, extra = choose_door_parameters(ranges, connection_rng)
            result = create_room_connections(
                plan, doors, min_clearance, extra, door_position_mode, position,
                selected, require_connected, connection_rng, door_rng,
            )
            if rotation_deg != 0:
                _rotate_result(result, rotation_deg)
            _check_result(result, count, expected_area, limits, require_connected, min_clearance)
        except ValueError as error:
            if not random_mode:
                raise
            reason = str(error)
            failures[reason] = failures.get(reason, 0) + 1
            continue

        mode = "random" if random_mode else "fixed"
        result.metadata["generation_type"] = mode
        result.generation_parameters.update({
            "width": w, "depth": h, "room_count": count, "layout_mode": layout_mode,
            "limits": limits, "requested": ranges, "door_width": doors,
            "rotation_deg": rotation_deg,
            "tilt_count": tilt_count, "tilt_angle_deg": tilt_angle_deg,
            "chamfer_count": chamfer_count, "chamfer_distance": chamfer_distance,
            "min_clearance": min_clearance, "extra_connections": extra,
            "door_position_mode": door_position_mode, "position": position,
            "require_connected": require_connected, "seed": seed, "seeds": seeds,
            "attempts": attempt, "max_attempts": max_attempts, "failures": failures,
        })
        return result

    raise ValueError(f"Versuchslimit erreicht (Anzahl {max_attempts}, Seed {seed}). {reason}")
