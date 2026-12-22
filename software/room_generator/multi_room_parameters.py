import math
import random

from software.room_generator.parameters import _check_number
from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE


def _limits(limits):
    result = {
        "min_total_area": 0, "max_total_area": None,
        "min_room_width": 2, "min_room_depth": 2,
        "min_room_area": 6, "max_room_area": None,
        "max_room_aspect_ratio": 4, "min_wall_length": 0.5,
    }
    if limits is None:
        return result
    if not isinstance(limits, dict):
        raise ValueError("limits muss ein Dictionary sein.")
    for name, value in limits.items():
        if name not in result:
            raise ValueError(f"Unbekannte Grenze '{name}'.")
        if value is None and name.startswith("max_"):
            result[name] = None
            continue
        _check_number(value, name)
        if value < 0:
            raise ValueError(f"{name} darf nicht negativ sein.")
        result[name] = value

    if min(result["min_room_width"], result["min_room_depth"]) <= LENGTH_TOLERANCE:
        raise ValueError("Mindestmaße müssen positiv sein.")
    ratio = result["max_room_aspect_ratio"]
    if ratio is not None and ratio < 1:
        raise ValueError("Seitenverhältnis muss mindestens 1 sein.")
    for kind in ("room", "total"):
        maximum = result[f"max_{kind}_area"]
        if maximum is not None and maximum < result[f"min_{kind}_area"]:
            raise ValueError("Höchstfläche kleiner als Mindestfläche.")
    return result


def _count(value, name, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} muss eine ganze Zahl ab {minimum} sein.")


def check_layout_feasibility(width, depth, room_count, limits, corridor=False):
    area = width * depth
    if not math.isfinite(area) or area < limits["min_total_area"] - AREA_TOLERANCE:
        raise ValueError("Gesamtfläche zu klein oder ungültig.")
    maximum = limits["max_total_area"]
    if maximum is not None and area > maximum + AREA_TOLERANCE:
        raise ValueError("Gesamtfläche zu groß.")
    if area < room_count * limits["min_room_area"] - AREA_TOLERANCE:
        raise ValueError("Zu wenig Platz für die Mindestflächen.")
    maximum = limits["max_room_area"]
    if maximum is not None and area > room_count * maximum + AREA_TOLERANCE:
        raise ValueError("Zu viel Fläche für die Raumanzahl.")
    if corridor:
        return
    columns = math.floor((width + LENGTH_TOLERANCE) / limits["min_room_width"])
    rows = math.floor((depth + LENGTH_TOLERANCE) / limits["min_room_depth"])
    if columns * rows < room_count:
        raise ValueError("Zu wenig Platz für die Räume.")


def validate_multi_room_parameters(width, depth, room_count, limits=None, door_width=0.9,
                                   min_clearance=0.3, extra_connections=0,
                                   door_position_mode="centered", position=None,
                                   require_connected=True, seed=None, max_attempts=100, check_space=True):
    _count(room_count, "room_count", 1)
    _count(extra_connections, "extra_connections", 0)
    _count(max_attempts, "max_attempts", 1)
    if seed is not None:
        _count(seed, "Seed", 0)
    if not isinstance(require_connected, bool):
        raise ValueError("require_connected muss bool sein.")
    for name, value in (("width", width), ("depth", depth), ("door_width", door_width)):
        _check_number(value, name)
        if value <= LENGTH_TOLERANCE:
            raise ValueError(f"{name} muss positiv sein.")
    _check_number(min_clearance, "min_clearance")
    if min_clearance < 0:
        raise ValueError("Randabstand darf nicht negativ sein.")
    if door_position_mode not in ("centered", "fixed", "relative", "random"):
        raise ValueError("Ungültiger Türmodus.")
    if door_position_mode in ("fixed", "relative"):
        _check_number(position, "position")
        if door_position_mode == "relative" and not 0 <= position <= 1:
            raise ValueError("Relative Türposition muss zwischen 0 und 1 liegen.")
        if door_position_mode == "fixed" and position < min_clearance + door_width / 2 - LENGTH_TOLERANCE:
            raise ValueError("Tür zu nah am Wandanfang.")
    elif position is not None:
        raise ValueError("position nur bei 'fixed' oder 'relative'.")

    limits = _limits(limits)
    if check_space:
        check_layout_feasibility(width, depth, room_count, limits)
    if room_count > 1 and require_connected:
        if door_width + 2 * min_clearance > max(width, depth) + LENGTH_TOLERANCE:
            raise ValueError("Zu wenig Platz für Tür und Randabstand.")
    return limits


def _range(value, name, integer=False, minimum=0):
    if isinstance(value, (list, tuple)):
        if len(value) != 2:
            raise ValueError(f"{name} braucht zwei Grenzen.")
        low, high = value
    else:
        low = high = value
    for bound in (low, high):
        if integer:
            _count(bound, name, minimum)
        else:
            _check_number(bound, name)
            if bound <= LENGTH_TOLERANCE:
                raise ValueError(f"{name} muss positiv sein.")
    if high < low:
        raise ValueError(f"Grenzen für {name} vertauscht.")
    return [low, high]


def get_multi_room_ranges(width, depth, room_count, door_width, extra_connections):
    return {
        "width": _range(width, "width"), "depth": _range(depth, "depth"),
        "room_count": _range(room_count, "room_count", True, 1),
        "door_width": _range(door_width, "door_width"),
        "extra_connections": _range(extra_connections, "extra_connections", True),
    }


def get_multi_room_seeds(seed):
    _count(seed, "Seed", 0)
    source = random.Random(seed)
    seeds = {}
    for name in ("dimensions", "layout", "connections", "doors", "changes"):
        seeds[name] = source.getrandbits(64)
    return seeds


def _choose(bounds, rng, integer=False):
    low, high = bounds
    if low > high + LENGTH_TOLERANCE:
        raise ValueError("Kein gültiger Wertebereich.")
    if low >= high:
        return low
    if integer:
        return rng.randint(low, high)
    return rng.uniform(low, high)


def choose_layout_parameters(ranges, limits, rng, corridor=False):
    count = _choose(ranges["room_count"], rng, True)
    min_area = max(limits["min_total_area"], count * limits["min_room_area"])
    max_area = math.inf
    if limits["max_total_area"] is not None:
        max_area = limits["max_total_area"]
    if limits["max_room_area"] is not None:
        max_area = min(max_area, count * limits["max_room_area"])

    w1, w2 = ranges["width"]
    h1, h2 = ranges["depth"]
    w1 = max(w1, limits["min_room_width"], min_area / h2)
    w2 = min(w2, max_area / h1)
    width = _choose((w1, w2), rng)
    h1 = max(h1, limits["min_room_depth"], min_area / width)
    h2 = min(h2, max_area / width)
    depth = _choose((h1, h2), rng)
    check_layout_feasibility(width, depth, count, limits, corridor)
    return width, depth, count


def choose_door_parameters(ranges, rng):
    low, high = ranges["door_width"]
    extra = _choose(ranges["extra_connections"], rng, True)
    if low == high:
        return low, extra
    return [low, high], extra


def check_extensions(corridor_width, layout, tilt_count, tilt_angle_deg, chamfer_count,
                     chamfer_distance, rotation_deg):
    if corridor_width is not None and layout is not None:
        raise ValueError("Flur und eigenes Layout nicht kombinierbar.")
    _count(tilt_count, "tilt_count", 0)
    _count(chamfer_count, "chamfer_count", 0)
    _check_number(tilt_angle_deg, "tilt_angle_deg")
    _check_number(chamfer_distance, "chamfer_distance")
    _check_number(rotation_deg, "rotation_deg")
    if tilt_count and not 0 < abs(tilt_angle_deg) < 90:
        raise ValueError("Neigungsbetrag muss zwischen 0° und 90° liegen.")
    if chamfer_count and chamfer_distance <= LENGTH_TOLERANCE:
        raise ValueError("chamfer_distance muss positiv sein.")
