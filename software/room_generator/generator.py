import random

from software.room_generator import shapes
from software.room_generator.parameters import choose_parameters, get_seeds, validate_parameters
from software.shared.geometry.floor_plan import FloorPlan
from software.shared.geometry.floor_plan_validation import validate_floor_plan
from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE


def _room_points(shape, dimensions):
    width = dimensions["width"]
    depth = dimensions["depth"]

    if shape == "rectangle":
        return shapes.rectangle_points(width, depth)

    if shape == "L":
        return shapes.l_shape_points(
            width, depth, dimensions["cutout_width"], dimensions["cutout_depth"]
        )

    if shape == "T":
        return shapes.t_shape_points(
            width, depth, dimensions["left_cutout_width"],
            dimensions["right_cutout_width"], dimensions["stem_depth"]
        )

    if shape == "U":
        return shapes.u_shape_points(
            width, depth, dimensions["notch_offset"],
            dimensions["notch_width"], dimensions["notch_depth"]
        )

    return shapes.z_shape_points(
        width, depth, dimensions["left_offset"],
        dimensions["right_offset"], dimensions["split_height"]
    )


def create_floor_plan(points, floor_plan_id, name=None):
    plan = FloorPlan(floor_plan_id)
    point_ids = []

    for point in points:
        number = len(point_ids) + 1
        point_id = f"P{number:03d}"
        plan.add_point(point_id, point)
        point_ids.append(point_id)

    plan.add_room("R001", point_ids, name)
    return plan


def _check_requirements(plan, dimensions, limits):
    errors = validate_floor_plan(
        plan,
        min_wall_length=limits["min_wall_length"],
        min_room_area=limits["min_area"],
    )
    max_area = limits["max_area"]
    if max_area is not None and plan.get_total_area() > max_area + AREA_TOLERANCE:
        errors.append(f"Fläche über der Obergrenze von {max_area} m².")

    width = dimensions["width"]
    depth = dimensions["depth"]
    ratio = limits["max_aspect_ratio"]
    if ratio is not None and max(width, depth) > ratio * min(width, depth) + LENGTH_TOLERANCE:
        errors.append(f"Seitenverhältnis größer als {ratio} zu 1.")
    return errors


def _set_generation_info(plan, settings, dimensions, attempt, dimension_seed, shape_seed):
    shape = settings["shape"]
    if shape == "rectangle":
        room_class = "A"
    else:
        room_class = "B"

    mode = "fixed"
    if settings["random_mode"]:
        mode = "random"

    plan.metadata = {
        "generation_type": mode,
        "room_class": room_class,
        "shape": shape,
    }
    plan.generation_parameters = {
        "requested_dimensions": settings["requested"],
        "dimensions": dimensions,
        "limits": settings["limits"],
        "seed": settings["seed"],
        "dimension_seed": dimension_seed,
        "shape_seed": shape_seed,
        "attempts": attempt,
        "max_attempts": settings["max_attempts"],
    }


def generate_room(shape, dimensions=None, floor_plan_id="FP0001", name=None,
                  seed=None, limits=None, max_attempts=100):
    """Maße in Metern, entweder als Festwert oder als Bereich [Minimum, Maximum]."""
    settings = validate_parameters(shape, dimensions, limits, seed, max_attempts)
    shape = settings["shape"]

    dimension_seed, shape_seed = get_seeds(settings["seed"])
    dimension_rng = random.Random(dimension_seed)
    shape_rng = random.Random(shape_seed)

    for attempt in range(1, max_attempts + 1):
        values = choose_parameters(settings, dimension_rng, shape_rng)
        try:
            points = _room_points(shape, values)
        except ValueError as error:
            if not settings["random_mode"]:
                raise
            last_error = str(error)
            continue

        plan = create_floor_plan(points, floor_plan_id, name)
        errors = _check_requirements(plan, values, settings["limits"])
        if not errors:
            _set_generation_info(plan, settings, values, attempt, dimension_seed, shape_seed)
            return plan

        last_error = " ".join(errors)
        if not settings["random_mode"]:
            raise ValueError(last_error)

    raise ValueError(
        f"Versuchslimit erreicht (Anzahl {max_attempts}, Seed {settings['seed']}). {last_error}"
    )
