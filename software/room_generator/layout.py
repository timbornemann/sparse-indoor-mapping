import math

from software.room_generator.subdivision import get_split_range, split_horizontal, split_vertical
from software.shared.geometry.floor_plan import FloorPlan
from software.shared.geometry.floor_plan_validation import require_valid_floor_plan, validate_floor_plan
from software.shared.geometry.tolerance import AREA_TOLERANCE, LENGTH_TOLERANCE, points_close


class Partition:
    def __init__(self, direction, first, second, position=None, ratio=None):
        if direction not in ("vertical", "horizontal"):
            raise ValueError("Ungültige Schnittrichtung.")
        if position is not None and ratio is not None:
            raise ValueError("Nur Position oder Verhältnis angeben.")
        for value in (position, ratio):
            if value is not None:
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError("Position oder Verhältnis ungültig.")
        if ratio is not None and not 0 < ratio < 1:
            raise ValueError("Schnittverhältnis muss zwischen 0 und 1 liegen.")
        self.direction = direction
        self.first = first
        self.second = second
        self.position = position
        self.ratio = ratio
        self.room_count = _count(first) + _count(second)


def _count(part):
    if isinstance(part, Partition):
        return part.room_count
    if isinstance(part, str) and part.strip():
        return 1
    raise ValueError("Raum-ID oder Teilung fehlt.")


def get_minimum_dimensions(part, min_width, min_depth):
    if isinstance(part, str):
        return min_width, min_depth
    w1, h1 = get_minimum_dimensions(part.first, min_width, min_depth)
    w2, h2 = get_minimum_dimensions(part.second, min_width, min_depth)
    if part.ratio is not None:
        first_share = part.ratio
        second_share = 1 - first_share
        if part.direction == "vertical":
            width = max(w1 / first_share, w2 / second_share)
            return width, max(h1, h2)
        depth = max(h1 / first_share, h2 / second_share)
        return max(w1, w2), depth
    if part.direction == "vertical":
        return w1 + w2, max(h1, h2)
    return max(w1, w2), h1 + h2


def _plan(count, columns, rows, number, rng):
    if count == 1:
        return f"R{number:03d}"

    choices = []
    for first_count in range(1, count):
        second_count = count - first_count
        needed = math.ceil(first_count / rows) + math.ceil(second_count / rows)
        if needed <= columns:
            choices.append(("vertical", first_count))
        needed = math.ceil(first_count / columns) + math.ceil(second_count / columns)
        if needed <= rows:
            choices.append(("horizontal", first_count))
    if not choices:
        raise ValueError("Zu wenig Platz für die Aufteilung.")

    if rng is None:
        best = math.inf
        for direction, first_count in choices:
            score = abs(count - 2 * first_count)
            if direction == "vertical" and rows > columns:
                score += 0.5
            if direction == "horizontal" and columns > rows:
                score += 0.5
            if score < best:
                best = score
                chosen = direction, first_count
    else:
        chosen = rng.choice(choices)

    direction, first_count = chosen
    second_count = count - first_count
    next_number = number + first_count
    if direction == "vertical":
        left = round(columns * first_count / count)
        left = max(left, math.ceil(first_count / rows))
        left = min(left, columns - math.ceil(second_count / rows))
        first = _plan(first_count, left, rows, number, rng)
        second = _plan(second_count, columns - left, rows, next_number, rng)
    else:
        bottom = round(rows * first_count / count)
        bottom = max(bottom, math.ceil(first_count / columns))
        bottom = min(bottom, rows - math.ceil(second_count / columns))
        first = _plan(first_count, columns, bottom, number, rng)
        second = _plan(second_count, columns, rows - bottom, next_number, rng)
    return Partition(direction, first, second)


def create_partition(rectangle, room_count, min_width=2, min_depth=2, rng=None):
    if type(room_count) is not int or room_count < 1:
        raise ValueError("room_count muss eine ganze Zahl ab 1 sein.")
    for value in (min_width, min_depth):
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            raise ValueError("Ungültige Mindestmaße.")
        if value <= LENGTH_TOLERANCE:
            raise ValueError("Mindestmaße müssen positiv sein.")
    columns = math.floor((rectangle.get_width() + LENGTH_TOLERANCE) / min_width)
    rows = math.floor((rectangle.get_depth() + LENGTH_TOLERANCE) / min_depth)
    if columns * rows < room_count:
        raise ValueError("Zu wenig Platz für die Räume.")
    return _plan(room_count, columns, rows, 1, rng)


# Auch für spätere feste Schnitte muss genug Platz bleiben.
def _fixed_bounds(part, direction, limits, other_side):
    if isinstance(part, str):
        return math.inf, -math.inf
    start1, end1 = _fixed_bounds(part.first, direction, limits, other_side)
    start2, end2 = _fixed_bounds(part.second, direction, limits, other_side)
    if part.direction != direction:
        return min(start1, start2), max(end1, end2)

    axis = 0 if direction == "vertical" else 1
    width = limits["min_room_width"]
    depth = limits["min_room_depth"]
    first = get_minimum_dimensions(part.first, width, depth)[axis]
    second = get_minimum_dimensions(part.second, width, depth)[axis]
    first = max(first, _count(part.first) * limits["min_room_area"] / other_side)
    second = max(second, _count(part.second) * limits["min_room_area"] / other_side)
    if part.position is not None:
        return min(start1, part.position - first), max(end2, part.position + second)
    return min(start1, start2 - first), max(end2, end1 + second)


def _cut_position(rectangle, part, limits, rng):
    first_count = _count(part.first)
    second_count = _count(part.second)
    w1, h1 = get_minimum_dimensions(part.first, limits["min_room_width"], limits["min_room_depth"])
    w2, h2 = get_minimum_dimensions(part.second, limits["min_room_width"], limits["min_room_depth"])
    if part.direction == "vertical":
        start = rectangle.lower.x
        size = rectangle.get_width()
        other = rectangle.get_depth()
        first_min, second_min = w1, w2
    else:
        start = rectangle.lower.y
        size = rectangle.get_depth()
        other = rectangle.get_width()
        first_min, second_min = h1, h2

    area = limits["min_room_area"]
    low, high = get_split_range(rectangle, part.direction, first_min, second_min,
                                first_count * area, second_count * area)
    first_bounds = _fixed_bounds(part.first, part.direction, limits, other)
    second_bounds = _fixed_bounds(part.second, part.direction, limits, other)
    low = max(low, first_bounds[1])
    high = min(high, second_bounds[0])
    maximum = limits["max_room_area"]
    if maximum is not None:
        low = max(low, start + size - second_count * maximum / other)
        high = min(high, start + first_count * maximum / other)

    ratio = limits["max_room_aspect_ratio"]
    if ratio is not None:
        if first_count == 1:
            low = max(low, start + other / ratio)
            high = min(high, start + other * ratio)
        if second_count == 1:
            low = max(low, start + size - other * ratio)
            high = min(high, start + size - other / ratio)
    if low > high + LENGTH_TOLERANCE:
        raise ValueError("Kein passender Schnitt möglich.")

    if part.position is not None:
        position = part.position
    elif part.ratio is not None:
        position = start + size * part.ratio
    elif rng is None:
        position = start + size * first_count / part.room_count
        position = max(low, min(position, high))
    else:
        position = rng.uniform(low, max(low, high))

    if position < low - LENGTH_TOLERANCE or position > high + LENGTH_TOLERANCE:
        raise ValueError(f"Schnitt bei {position} m außerhalb von {low} bis {high} m.")
    return position


def check_room_size(rectangle, limits, room_area=None):
    if rectangle.get_width() < limits["min_room_width"] - LENGTH_TOLERANCE:
        raise ValueError("Raum zu schmal.")
    if rectangle.get_depth() < limits["min_room_depth"] - LENGTH_TOLERANCE:
        raise ValueError("Raumtiefe zu gering.")
    if room_area is None:
        room_area = rectangle.get_area()
    if room_area < limits["min_room_area"] - AREA_TOLERANCE:
        raise ValueError("Mindestfläche unterschritten.")
    maximum = limits["max_room_area"]
    if maximum is not None and room_area > maximum + AREA_TOLERANCE:
        raise ValueError("Raumfläche zu groß.")
    ratio = limits["max_room_aspect_ratio"]
    if ratio is not None and rectangle.get_aspect_ratio() > ratio + LENGTH_TOLERANCE:
        raise ValueError("Verhältnis der Seiten zu groß.")


def _divide(rectangle, part, limits, rng, rectangles):
    if isinstance(part, str):
        if part in rectangles:
            raise ValueError(f"Doppelte Raum-ID {part}.")
        check_room_size(rectangle, limits)
        rectangles[part] = rectangle
        return

    position = _cut_position(rectangle, part, limits, rng)
    if part.direction == "vertical":
        first, second = split_vertical(rectangle, position)
    else:
        first, second = split_horizontal(rectangle, position)
    _divide(first, part.first, limits, rng, rectangles)
    _divide(second, part.second, limits, rng, rectangles)


def create_layout(rectangle, part, limits=None, rng=None):
    _count(part)
    sizes = {"min_room_width": 2, "min_room_depth": 2, "min_room_area": 0,
             "max_room_area": None, "max_room_aspect_ratio": None}
    if limits is not None:
        sizes.update(limits)
    width, depth = get_minimum_dimensions(part, sizes["min_room_width"], sizes["min_room_depth"])
    if width > rectangle.get_width() + LENGTH_TOLERANCE or depth > rectangle.get_depth() + LENGTH_TOLERANCE:
        raise ValueError("Zu wenig Platz für die Schnitte.")

    rectangles = {}
    _divide(rectangle, part, sizes, rng, rectangles)
    return rectangles


def get_or_add_point(plan, point):
    for point_id, other in plan.points.items():
        if points_close(point, other):
            return point_id
    number = len(plan.points) + 1
    while f"P{number:03d}" in plan.points:
        number += 1
    point_id = f"P{number:03d}"
    plan.add_point(point_id, point)
    return point_id


def build_floor_plan(rectangles, floor_plan_id="FP0500"):
    plan = FloorPlan(floor_plan_id)
    if not rectangles:
        raise ValueError("Raumaufteilung fehlt.")
    xs = []
    ys = []
    for room_id in sorted(rectangles):
        ids = []
        for point in rectangles[room_id].get_corners():
            ids.append(get_or_add_point(plan, point))
            xs.append(point.x)
            ys.append(point.y)
        plan.add_room(room_id, ids)

    require_valid_floor_plan(plan)
    expected = (max(xs) - min(xs)) * (max(ys) - min(ys))
    if abs(plan.get_total_area() - expected) > AREA_TOLERANCE:
        raise ValueError("Lücke im Grundriss.")
    plan.metadata["room_class"] = "C"
    plan.metadata["reference_angle_deg"] = 0
    return plan


def _join_parts(parts, direction):
    result = parts[-1]
    for index in range(len(parts) - 2, -1, -1):
        result = Partition(direction, parts[index], result)
    return result


def create_regular_layout(base, count, limits):
    for groups in range(1, count + 1):
        for direction in ("horizontal", "vertical"):
            inside = "vertical" if direction == "horizontal" else "horizontal"
            strips = []
            number = 1
            for index in range(groups):
                amount = count // groups
                if index < count % groups:
                    amount += 1
                ids = []
                for item in range(amount):
                    ids.append(f"R{number:03d}")
                    number += 1
                strips.append(_join_parts(ids, inside))
            tree = _join_parts(strips, direction)
            try:
                rooms = create_layout(base, tree, limits)
            except ValueError:
                continue
            plan = build_floor_plan(rooms)
            shortest = limits["min_wall_length"]
            errors = validate_floor_plan(plan, min_wall_length=shortest)
            if not errors:
                return rooms
    raise ValueError("Keine passende Rasteraufteilung.")


def _corridor_side(rectangles, side, count, direction, limits):
    if direction == "horizontal":
        step = side.get_width() / count
    else:
        step = side.get_depth() / count
    remaining = side
    for index in range(1, count + 1):
        if index == count:
            room = remaining
        elif direction == "horizontal":
            room, remaining = split_vertical(remaining, side.lower.x + index * step)
        else:
            room, remaining = split_horizontal(remaining, side.lower.y + index * step)
        check_room_size(room, limits)
        room_id = f"R{len(rectangles) + 1:03d}"
        rectangles[room_id] = room


def create_corridor_layout(base, count, corridor_width, direction, limits, first_side=None):
    if type(count) is not int or count < 2:
        raise ValueError("Mit Flur mindestens zwei Räume.")
    if direction not in ("horizontal", "vertical"):
        raise ValueError("Ungültige Flurrichtung.")
    if isinstance(corridor_width, bool) or not isinstance(corridor_width, (int, float)):
        raise ValueError("Flurbreite muss eine Zahl sein.")
    if not math.isfinite(corridor_width) or corridor_width <= LENGTH_TOLERANCE:
        raise ValueError("Ungültige Flurbreite.")
    if first_side is None:
        first_side = (count - 1) // 2
    if type(first_side) is not int or not 0 <= first_side < count:
        raise ValueError("Ungültige Anzahl für first_side.")
    second_side = count - 1 - first_side

    if direction == "horizontal":
        start = base.lower.y
        free = base.get_depth() - corridor_width
        split = split_horizontal
    else:
        start = base.lower.x
        free = base.get_width() - corridor_width
        split = split_vertical

    if first_side == 0:
        corridor, second = split(base, start + corridor_width)
    elif second_side == 0:
        first, corridor = split(base, start + free)
    else:
        first, rest = split(base, start + free / 2)
        corridor, second = split(rest, start + free / 2 + corridor_width)

    maximum = limits["max_room_area"]
    if corridor.get_area() < limits["min_room_area"] - AREA_TOLERANCE:
        raise ValueError("Flurfläche zu klein.")
    if maximum is not None and corridor.get_area() > maximum + AREA_TOLERANCE:
        raise ValueError("Flurfläche zu groß.")
    rectangles = {"R001": corridor}
    if first_side:
        _corridor_side(rectangles, first, first_side, direction, limits)
    if second_side:
        _corridor_side(rectangles, second, second_side, direction, limits)
    return rectangles
