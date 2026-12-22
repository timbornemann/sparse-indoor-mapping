import copy
import math

from software.shared.geometry.floor_plan import _check_id
from software.shared.geometry.floor_plan_validation import require_valid_floor_plan, validate_floor_plan
from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE
from software.shared.geometry.transform import rotate_point
from software.shared.geometry.vector import Vector2
from software.shared.geometry.walls import build_walls, get_wall_length


def get_bounding_box(plan):
    if not plan.points:
        raise ValueError("Grundriss hat keine Punkte.")

    x_values = []
    y_values = []
    for point in plan.points.values():
        x_values.append(point.x)
        y_values.append(point.y)

    lower = Vector2(min(x_values), min(y_values))
    upper = Vector2(max(x_values), max(y_values))
    return lower, upper


def get_bounding_box_center(plan):
    lower, upper = get_bounding_box(plan)
    return lower + (upper - lower) / 2


def create_variant(plan, floor_plan_id):
    require_valid_floor_plan(plan)
    _check_id(floor_plan_id, "Die neue Grundriss-ID")
    base_id = plan.metadata.get("base_floor_plan_id", plan.floor_plan_id)
    ancestors = list(plan.metadata.get("ancestor_ids", []))
    ancestors.append(plan.floor_plan_id)
    if floor_plan_id in ancestors or floor_plan_id == base_id:
        raise ValueError("Grundriss-ID schon vergeben.")

    variant = copy.deepcopy(plan)
    variant.floor_plan_id = floor_plan_id
    info = variant.metadata
    info["base_floor_plan_id"] = base_id
    info["parent_floor_plan_id"] = plan.floor_plan_id
    info["ancestor_ids"] = ancestors
    if "room_class" in info:
        info.setdefault("base_room_class", info["room_class"])

    if info.get("room_class") in ("A", "B") and info.get("generation_type") in ("fixed", "random"):
        info.setdefault("reference_angle_deg", 0)
    return variant


def record_modification(variant, change):
    parameters = variant.generation_parameters
    limits = parameters.get("limits", {})
    minimum = max(limits.get("min_wall_length", 0), change.get("min_wall_length", 0))
    errors = validate_floor_plan(
        variant,
        min_wall_length=minimum,
        min_room_area=limits.get("min_area", 0),
    )
    if errors:
        raise ValueError("\n".join(errors))
    maximum = limits.get("max_area")
    if maximum is not None and variant.get_total_area() > maximum + AREA_TOLERANCE:
        raise ValueError(f"Fläche über der Obergrenze von {maximum} m².")

    if "modifications" not in parameters:
        parameters["modifications"] = []
    parameters["modifications"].append(change)


def _check_preserved_geometry(plan, variant):
    for room_id in plan.rooms:
        difference = variant.get_room_area(room_id) - plan.get_room_area(room_id)
        if abs(difference) > AREA_TOLERANCE:
            raise ValueError(f"Fläche von Raum {room_id} verändert.")

    before = build_walls(plan)
    after = build_walls(variant)
    if before.keys() != after.keys():
        raise ValueError("Wandzuordnung verändert.")
    for key in before:
        length = get_wall_length(plan, before[key])
        new_length = get_wall_length(variant, after[key])
        if abs(new_length - length) > LENGTH_TOLERANCE:
            raise ValueError(f"Länge von Wand {key} verändert.")


def rotate_floor_plan(plan, angle_deg, floor_plan_id, center=None):
    if isinstance(angle_deg, bool) or not isinstance(angle_deg, (int, float)):
        raise ValueError("Drehwinkel muss eine Zahl sein.")
    if not math.isfinite(angle_deg):
        raise ValueError("Drehwinkel muss endlich sein.")

    variant = create_variant(plan, floor_plan_id)
    if center is None:
        center = get_bounding_box_center(plan)
    if not isinstance(center, Vector2):
        raise ValueError("Drehzentrum muss ein Vector2 sein.")

    angle = math.radians(angle_deg % 360)
    for point_id, point in plan.points.items():
        variant.points[point_id] = rotate_point(point, angle, center)

    info = variant.metadata
    if "reference_angle_deg" in info:
        info["reference_angle_deg"] = (info["reference_angle_deg"] + angle_deg) % 90
    _check_preserved_geometry(plan, variant)
    record_modification(variant, {
        "type": "rotation", "angle_deg": angle_deg, "center": [center.x, center.y],
    })
    return variant
