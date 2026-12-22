import random

from software.room_generator.generator import generate_room
from software.room_generator.multi_room_generator import generate_multi_room_plan
from software.room_generator.variations import generate_random_variant
from software.shared.geometry.floor_plan_validation import require_valid_floor_plan
from software.shared.geometry.manhattan import is_manhattan


ROOM_CLASSES = ("A", "B", "C", "D", "E")
COMPLEX_SHAPES = ("L", "T", "U", "Z")


def generate_class_a(floor_plan_id, seed):
    dimensions = {"width": [3, 10], "depth": [3, 10]}
    limits = {"min_area": 9, "min_wall_length": 0.5, "max_aspect_ratio": 3}
    return generate_room("rectangle", dimensions, floor_plan_id, seed=seed, limits=limits)


def generate_class_b(floor_plan_id, seed, shape=None):
    if shape is None:
        shape = random.Random(seed).choice(COMPLEX_SHAPES)
    if shape not in COMPLEX_SHAPES:
        raise ValueError("Klasse B erlaubt nur L, T, U oder Z.")

    dimensions = {"width": [4, 12], "depth": [4, 12]}
    limits = {"min_area": 10, "min_wall_length": 0.5, "min_section_width": 1}
    return generate_room(shape, dimensions, floor_plan_id, seed=seed, limits=limits)


def generate_class_c(floor_plan_id, seed):
    rng = random.Random(seed)
    corridor_width = None
    direction = "horizontal"

    if rng.randint(1, 5) == 1:
        corridor_width = 1.5
        direction = rng.choice(["horizontal", "vertical"])

    return generate_multi_room_plan(
        width=[8, 16], depth=[6, 12], room_count=[2, 6],
        floor_plan_id=floor_plan_id, seed=seed,
        door_width=[0.8, 1.2], door_position_mode="random", extra_connections=[0, 1],
        corridor_width=corridor_width, corridor_direction=direction,
    )


def generate_class_d(floor_plan_id, seed, shape=None):
    rng = random.Random(seed)
    change = rng.choice(["tilt", "chamfer"])
    change_seed = rng.getrandbits(64)
    if shape is None:
        shape = rng.choice(["rectangle", "L", "T", "U", "Z"])
    if shape != "rectangle" and shape not in COMPLEX_SHAPES:
        raise ValueError("Ungültige Form für Klasse D.")

    base_id = floor_plan_id + "-base"
    if shape == "rectangle":
        base = generate_class_a(base_id, seed)
    else:
        base = generate_class_b(base_id, seed, shape)

    tilt = {"tilt_count": [1, 2], "tilt_angle_deg": [5, 30]}
    chamfer = {"chamfer_count": [1, 2], "chamfer_distance": [0.5, 1.5]}
    first = tilt
    second = chamfer
    if change == "chamfer":
        first = chamfer
        second = tilt

    try:
        return generate_random_variant(base, floor_plan_id, first, seed=change_seed)
    except ValueError:
        return generate_random_variant(base, floor_plan_id, second, seed=change_seed)


def generate_class_e(floor_plan_id, seed):
    rng = random.Random(seed)
    change = rng.choice(["tilt", "chamfer", "both"])
    tilt_count = 0
    chamfer_count = 0
    if change in ("tilt", "both"):
        tilt_count = 1
    if change in ("chamfer", "both"):
        chamfer_count = 1

    return generate_multi_room_plan(
        width=[10, 16], depth=[8, 12], room_count=[2, 6],
        floor_plan_id=floor_plan_id, seed=seed,
        door_width=[0.8, 1.2], door_position_mode="random", extra_connections=[0, 1],
        tilt_count=tilt_count, tilt_angle_deg=rng.uniform(5, 30),
        chamfer_count=chamfer_count, chamfer_distance=rng.uniform(0.5, 1.5),
    )


def generate_floor_plan(room_class, floor_plan_id="FP0001", seed=None, shape=None):
    """Ohne Seed wird ein neuer Seed gewählt und im Grundriss gespeichert."""
    if room_class not in ROOM_CLASSES:
        raise ValueError(f"Unbekannte Raumklasse '{room_class}'.")
    if not isinstance(floor_plan_id, str) or not floor_plan_id.strip():
        raise ValueError("Ungültige Grundriss-ID.")
    if seed is None:
        seed = random.SystemRandom().getrandbits(64)
    if type(seed) is not int or seed < 0:
        raise ValueError("Seed muss eine ganze Zahl ab 0 sein.")

    if room_class == "A" and shape not in (None, "rectangle"):
        raise ValueError("Klasse A erlaubt nur Rechtecke.")
    if room_class in ("C", "E") and shape is not None:
        raise ValueError(f"Klasse {room_class} erlaubt keine Formvorgabe.")

    if room_class == "A":
        plan = generate_class_a(floor_plan_id, seed)
    elif room_class == "B":
        plan = generate_class_b(floor_plan_id, seed, shape)
    elif room_class == "C":
        plan = generate_class_c(floor_plan_id, seed)
    elif room_class == "D":
        plan = generate_class_d(floor_plan_id, seed, shape)
    else:
        plan = generate_class_e(floor_plan_id, seed)

    require_valid_floor_plan(plan)
    expected_manhattan = room_class in ("A", "B", "C")
    if plan.metadata["room_class"] != room_class or is_manhattan(plan) != expected_manhattan:
        raise ValueError(f"{floor_plan_id} passt nicht zu Klasse {room_class}.")
    return plan
