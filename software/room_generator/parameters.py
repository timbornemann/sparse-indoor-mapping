import math
import random

from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE


def _check_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} muss eine Zahl sein.")
    if not math.isfinite(value):
        raise ValueError(f"{name} muss endlich sein.")


def _bounds(value, name):
    if isinstance(value, (list, tuple)):
        if len(value) != 2:
            raise ValueError(f"{name} braucht zwei Grenzen.")
        low, high = value
    else:
        low = value
        high = value

    _check_number(low, name)
    _check_number(high, name)
    if low <= LENGTH_TOLERANCE or high < low:
        raise ValueError(f"Ungültiger Bereich für {name}.")
    return low, high


def choose_value(value, rng):
    low, high = _bounds(value, "Maß")
    if low == high:
        return low
    return rng.uniform(low, high)


def _check_limits(limits):
    result = {
        "min_wall_length": 0,
        "min_section_width": 0,
        "min_area": 0,
        "max_area": None,
        "max_aspect_ratio": None,
    }
    if limits is None:
        return result
    if not isinstance(limits, dict):
        raise ValueError("limits muss ein Dictionary sein.")

    for name, value in limits.items():
        if name not in result:
            raise ValueError(f"Unbekannte Grenze '{name}'.")
        if value is None and name in ("max_area", "max_aspect_ratio"):
            continue
        _check_number(value, name)
        if value < 0:
            raise ValueError(f"{name} darf nicht negativ sein.")
        result[name] = value

    if result["max_area"] is not None:
        if result["max_area"] <= AREA_TOLERANCE or result["max_area"] < result["min_area"]:
            raise ValueError("max_area zu klein.")
    if result["max_aspect_ratio"] is not None and result["max_aspect_ratio"] < 1:
        raise ValueError("max_aspect_ratio muss mindestens 1 sein.")
    return result


def _shape_name(shape):
    if not isinstance(shape, str):
        raise ValueError("Raumform muss ein Text sein.")
    shape = shape.strip().upper()
    if shape in ("RECTANGLE", "RECHTECK"):
        return "rectangle"
    if shape in ("L", "T", "U", "Z"):
        return shape
    raise ValueError(f"Unbekannte Raumform '{shape}'.")


def _fixed_defaults(shape, width, depth):
    if shape == "L":
        return {"cutout_width": width / 2, "cutout_depth": depth / 2}
    if shape == "T":
        return {"left_cutout_width": width / 4, "right_cutout_width": width / 4,
                "stem_depth": depth / 2}
    if shape == "U":
        return {"notch_offset": width / 4, "notch_width": width / 2, "notch_depth": depth / 2}
    if shape == "Z":
        return {"left_offset": width / 4, "right_offset": width / 4, "split_height": depth / 2}
    return {}


def _width_parts(shape, wall, section):
    both = max(wall, section)
    if shape == "L":
        return {"cutout_width": wall}, both
    if shape == "T":
        return {"left_cutout_width": wall, "right_cutout_width": wall}, both
    if shape == "U":
        return {"notch_offset": both, "notch_width": wall}, both
    if shape == "Z":
        return {"left_offset": wall, "right_offset": wall}, section
    return {}, both


def _depth_parts(shape, wall, section):
    both = max(wall, section)
    if shape == "L":
        return {"cutout_depth": wall}, both
    if shape == "T":
        return {"stem_depth": wall}, both
    if shape == "U":
        return {"notch_depth": wall}, section
    if shape == "Z":
        return {"split_height": both}, both
    return {}, both


def _restrict(bounds, minimum, maximum, name):
    low, high = bounds
    if minimum > maximum + LENGTH_TOLERANCE:
        raise ValueError(f"Kein gültiger Bereich für {name}.")
    if high < minimum - LENGTH_TOLERANCE or low > maximum + LENGTH_TOLERANCE:
        raise ValueError(f"Zu wenig Platz für {name}.")

    if minimum >= high:
        return high, high
    if maximum <= low or low == high:
        return low, low
    if minimum > maximum:
        return minimum, minimum
    return max(low, minimum), min(high, maximum)


def _prepare_axis(name, dimensions, parts, remainder):
    low, high = _bounds(dimensions[name], name)
    needed = remainder
    ranges = {}
    for part, minimum in parts.items():
        bounds = _bounds(dimensions.get(part, [minimum, high]), part)
        ranges[part] = _restrict(bounds, minimum, high, part)
        needed += ranges[part][0]

    size = _restrict((low, high), needed, high, name)
    return {"size": size, "parts": ranges, "needed": needed}


def _width_range(shape, horizontal, vertical, limits):
    min_depth, max_depth = vertical["size"]
    ratio = limits["max_aspect_ratio"]
    min_area = limits["min_area"]
    max_area = limits["max_area"]

    if horizontal["size"][1] * max_depth < min_area - AREA_TOLERANCE:
        raise ValueError("Mindestfläche nicht erreichbar.")

    smallest = min_area / max_depth
    largest = horizontal["size"][1]
    if ratio is not None:
        smallest = max(smallest, min_depth / ratio, math.sqrt(min_area / ratio))
        largest = min(largest, max_depth * ratio)

    if shape == "rectangle" and max_area is not None:
        largest = min(largest, max_area / min_depth)
        if ratio is not None:
            largest = min(largest, math.sqrt(max_area * ratio))
    return _restrict(horizontal["size"], smallest, largest, "width")


def validate_parameters(shape, dimensions=None, limits=None, seed=None, max_attempts=100):
    shape = _shape_name(shape)
    limits = _check_limits(limits)
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("max_attempts muss eine ganze Zahl ab 1 sein.")
    if seed is not None and (type(seed) is not int or seed < 0):
        raise ValueError("Seed muss eine ganze Zahl ab 0 sein.")
    if dimensions is None:
        dimensions = {}
    if not isinstance(dimensions, dict):
        raise ValueError("dimensions muss ein Dictionary sein.")

    wall = max(limits["min_wall_length"], 2 * LENGTH_TOLERANCE)
    section = max(limits["min_section_width"], 2 * LENGTH_TOLERANCE)
    x_parts, x_rest = _width_parts(shape, wall, section)
    y_parts, y_rest = _depth_parts(shape, wall, section)

    names = ["width", "depth"] + list(x_parts) + list(y_parts)
    requested = {}
    random_mode = False
    for name, value in dimensions.items():
        if name not in names:
            raise ValueError(f"{name} passt nicht zur Form {shape}.")
        low, high = _bounds(value, name)
        if low == high:
            requested[name] = low
        else:
            requested[name] = [low, high]
            random_mode = True

    if seed is not None and len(requested) < len(names):
        random_mode = True

    values = requested.copy()
    if random_mode:
        if shape != "rectangle" and limits["min_area"] == limits["max_area"]:
            raise ValueError("Bei Zufallsmaßen muss min_area kleiner als max_area sein.")
        values.setdefault("width", [3, 10])
        values.setdefault("depth", [3, 10])
        if seed is None:
            seed = random.SystemRandom().getrandbits(64)
    else:
        values.setdefault("width", 8)
        values.setdefault("depth", 6)
        defaults = _fixed_defaults(shape, values["width"], values["depth"])
        for name, value in defaults.items():
            values.setdefault(name, value)

    horizontal = _prepare_axis("width", values, x_parts, x_rest)
    vertical = _prepare_axis("depth", values, y_parts, y_rest)
    horizontal["size"] = _width_range(shape, horizontal, vertical, limits)

    return {
        "shape": shape, "requested": requested, "limits": limits,
        "horizontal": horizontal, "vertical": vertical,
        "random_mode": random_mode, "seed": seed, "max_attempts": max_attempts,
    }


def get_seeds(seed):
    if seed is None:
        return None, None
    source = random.Random(seed)
    dimension_seed = source.getrandbits(64)
    shape_seed = source.getrandbits(64)
    return dimension_seed, shape_seed


def _choose_parts(axis, size, rng, result):
    free_space = size - axis["needed"]
    for name, bounds in axis["parts"].items():
        minimum, maximum = bounds
        maximum = min(maximum, minimum + max(0, free_space))
        value = choose_value((minimum, maximum), rng)
        result[name] = value
        free_space -= value - minimum


def choose_parameters(settings, dimension_rng, shape_rng):
    horizontal = settings["horizontal"]
    vertical = settings["vertical"]
    width = choose_value(horizontal["size"], dimension_rng)

    limits = settings["limits"]
    ratio = limits["max_aspect_ratio"]
    low = limits["min_area"] / width
    high = vertical["size"][1]
    if ratio is not None:
        low = max(low, width / ratio)
        high = min(high, width * ratio)
    if settings["shape"] == "rectangle" and limits["max_area"] is not None:
        high = min(high, limits["max_area"] / width)
    depth_range = _restrict(vertical["size"], low, high, "depth")
    depth = choose_value(depth_range, dimension_rng)

    result = {"width": width, "depth": depth}
    _choose_parts(horizontal, width, shape_rng, result)
    _choose_parts(vertical, depth, shape_rng, result)
    return result


def _variation_range(value, name):
    if isinstance(value, (list, tuple)):
        if len(value) != 2:
            raise ValueError(f"{name} braucht zwei Grenzen.")
        low, high = value
    else:
        low = value
        high = value
    _check_number(low, name)
    _check_number(high, name)
    if low > high:
        raise ValueError(f"Grenzen für {name} vertauscht.")
    return [low, high]


def _count_range(value, name):
    low, high = _variation_range(value, name)
    if type(low) is not int or type(high) is not int or low < 0:
        raise ValueError(f"{name} braucht ganze Zahlen ab 0.")
    return [low, high]


def validate_variation_parameters(options=None, seed=None, max_attempts=100):
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("max_attempts muss eine ganze Zahl ab 1 sein.")
    if seed is None:
        seed = random.SystemRandom().getrandbits(64)
    if type(seed) is not int or seed < 0:
        raise ValueError("Seed muss eine ganze Zahl ab 0 sein.")

    if options is None:
        options = {"tilt_count": [0, 2], "chamfer_count": [0, 3], "rotation_deg": [0, 360]}
    if not isinstance(options, dict):
        raise ValueError("options muss ein Dictionary sein.")
    allowed = ("tilt_count", "tilt_angle_deg", "tilt_direction", "chamfer_count",
               "chamfer_distance", "symmetric_chamfers", "rotation_deg")
    for name in options:
        if name not in allowed:
            raise ValueError(f"Unbekannte Option '{name}'.")

    angles = _variation_range(options.get("tilt_angle_deg", [2, 30]), "tilt_angle_deg")
    if angles[0] <= 0 or angles[1] >= 90:
        raise ValueError("tilt_angle_deg muss zwischen 0° und 90° liegen.")
    direction = options.get("tilt_direction", "both")
    if direction not in ("positive", "negative", "both"):
        raise ValueError("Ungültiger Wert für tilt_direction.")
    symmetric = options.get("symmetric_chamfers", True)
    if not isinstance(symmetric, bool):
        raise ValueError("symmetric_chamfers muss True oder False sein.")

    bounds = _bounds(options.get("chamfer_distance", [0.3, 1.5]), "chamfer_distance")
    ranges = {
        "tilt_count": _count_range(options.get("tilt_count", 0), "tilt_count"),
        "tilt_angle_deg": angles,
        "tilt_direction": direction,
        "chamfer_count": _count_range(options.get("chamfer_count", 0), "chamfer_count"),
        "chamfer_distance": list(bounds),
        "symmetric_chamfers": symmetric,
        "rotation_deg": _variation_range(options.get("rotation_deg", 0), "rotation_deg"),
    }
    geometry_seed, rotation_seed = get_seeds(seed)
    low, high = ranges["rotation_deg"]
    rotation = low
    if low != high:
        rotation = random.Random(rotation_seed).uniform(low, high)
    return {
        "options": ranges, "seed": seed, "max_attempts": max_attempts,
        "geometry_seed": geometry_seed, "rotation_seed": rotation_seed,
        "rotation_deg": rotation,
    }


def _draw_count(bounds, rng):
    low, high = bounds
    if low == high:
        return low
    return rng.randint(low, high)


def choose_variation_parameters(settings, rng, corner_count):
    options = settings["options"]
    tilts = _draw_count(options["tilt_count"], rng)
    cuts = _draw_count(options["chamfer_count"], rng)
    if tilts > corner_count or cuts > corner_count:
        raise ValueError("Zu wenige Wände oder Ecken.")

    angles = []
    low, high = options["tilt_angle_deg"]
    for index in range(tilts):
        angle = low
        if low != high:
            angle = rng.uniform(low, high)
        direction = options["tilt_direction"]
        if direction == "both":
            direction = rng.choice(["positive", "negative"])
        if direction == "negative":
            angle = -angle
        angles.append(angle)

    distances = []
    for index in range(cuts):
        first = choose_value(options["chamfer_distance"], rng)
        second = first
        if not options["symmetric_chamfers"]:
            second = choose_value(options["chamfer_distance"], rng)
        distances.append([first, second])

    return {"angles_deg": angles, "distances": distances, "rotation_deg": settings["rotation_deg"]}
