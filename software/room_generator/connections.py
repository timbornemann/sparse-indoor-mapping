import copy
import math

from software.shared.geometry.floor_plan_validation import validate_floor_plan
from software.shared.geometry.openings import add_opening
from software.shared.geometry.tolerance import LENGTH_TOLERANCE
from software.shared.geometry.walls import build_walls, get_wall_length


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} muss eine endliche Zahl sein.")


def get_door_position_range(length, door_width=0.9, min_clearance=0.3):
    _number(length, "Wandlänge")
    _number(door_width, "Türbreite")
    _number(min_clearance, "Randabstand")
    if length <= LENGTH_TOLERANCE or door_width <= LENGTH_TOLERANCE or min_clearance < 0:
        raise ValueError("Wandlänge, Türbreite oder Randabstand ungültig.")
    low = min_clearance + door_width / 2
    high = length - low
    if high < low - LENGTH_TOLERANCE:
        return None
    if high < low:
        return length / 2, length / 2
    return low, high


def choose_door_position(length, door_width, min_clearance, mode="centered", position=None, rng=None):
    bounds = get_door_position_range(length, door_width, min_clearance)
    if bounds is None:
        raise ValueError(f"Tür ({door_width} m) passt nicht in die Wand ({length} m).")
    low, high = bounds
    if mode == "centered":
        return length / 2
    if mode == "random":
        if rng is None:
            raise ValueError("Zufallsgenerator für Türposition fehlt.")
        return rng.uniform(low, high)
    _number(position, "Türposition")
    if mode == "relative":
        if not 0 <= position <= 1:
            raise ValueError("Relative Türposition muss zwischen 0 und 1 liegen.")
        return low + position * (high - low)
    if mode != "fixed":
        raise ValueError("Ungültiger Türmodus.")
    if position < low - LENGTH_TOLERANCE or position > high + LENGTH_TOLERANCE:
        raise ValueError(f"Türmitte nur von {low} bis {high} m möglich.")
    return position


def get_possible_connections(plan, door_width=0.9, min_clearance=0.3, fixed_position=None):
    result = {}
    for key, wall in build_walls(plan).items():
        if not wall.is_interior():
            continue
        length = get_wall_length(plan, wall)
        bounds = get_door_position_range(length, door_width, min_clearance)
        if bounds is None:
            continue
        if fixed_position is not None:
            _number(fixed_position, "Türposition")
            low, high = bounds
            if fixed_position < low - LENGTH_TOLERANCE or fixed_position > high + LENGTH_TOLERANCE:
                continue
        pair = tuple(wall.room_ids)
        if pair not in result:
            result[pair] = []
        result[pair].append(key)
    return result


# Jede Tür erschließt genau einen weiteren Raum. So reichen n - 1 Türen.
def select_required_connections(room_ids, possible, rng=None):
    rooms = sorted(room_ids)
    if not rooms:
        raise ValueError("Keine Räume für die Türplanung.")
    reached = [rooms[0]]
    selected = []
    while len(reached) < len(rooms):
        choices = []
        for pair in sorted(possible):
            first, second = pair
            if (first in reached) != (second in reached):
                choices.append(pair)
        if not choices:
            missing = []
            for room in rooms:
                if room not in reached:
                    missing.append(room)
            raise ValueError(f"Räume {missing} nicht erreichbar.")

        pair = choices[0]
        if rng is not None:
            pair = rng.choice(choices)
        selected.append(pair)
        first, second = pair
        if first in reached:
            reached.append(second)
        else:
            reached.append(first)
    return selected


def select_extra_connections(possible, selected, count, rng=None):
    if type(count) is not int or count < 0:
        raise ValueError("extra_connections muss eine ganze Zahl ab 0 sein.")
    available = []
    for pair in sorted(possible):
        if pair not in selected:
            available.append(pair)
    if count > len(available):
        raise ValueError(f"Nur {len(available)} von {count} Zusatztüren möglich.")
    if rng is not None:
        rng.shuffle(available)
    return available[:count]


def _fixed_pairs(pairs, possible):
    if not isinstance(pairs, (list, tuple)):
        raise ValueError("Liste von Raumpaaren erwartet.")
    selected = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError("Zwei Raum-IDs nötig.")
        if not isinstance(pair[0], str) or not isinstance(pair[1], str):
            raise ValueError("Raum-IDs müssen Text sein.")
        key = tuple(sorted(pair))
        if key not in possible:
            raise ValueError(f"Keine passende Wand für {key}.")
        if key in selected:
            raise ValueError(f"Doppelte Verbindung {key}.")
        selected.append(key)
    return selected


def create_room_connections(plan, door_width=0.9, min_clearance=0.3, extra_connections=0,
                            door_position_mode="centered", position=None, pairs=None,
                            require_connected=True, connection_rng=None, door_rng=None):
    if plan.openings:
        raise ValueError("Plan hat bereits Öffnungen.")
    if isinstance(door_width, (tuple, list)):
        if len(door_width) != 2:
            raise ValueError("Zwei Grenzen für Türbreite nötig.")
        minimum, maximum = door_width
    else:
        minimum = maximum = door_width
    _number(minimum, "Mindestbreite der Tür")
    _number(maximum, "Maximale Türbreite")
    if maximum < minimum or minimum <= LENGTH_TOLERANCE:
        raise ValueError("Ungültiger Bereich für Türbreiten.")
    fixed = None
    if door_position_mode == "fixed":
        fixed = position
    possible = get_possible_connections(plan, minimum, min_clearance, fixed)
    if pairs is not None:
        selected = _fixed_pairs(pairs, possible)
    elif require_connected:
        selected = select_required_connections(plan.rooms, possible, connection_rng)
    else:
        selected = []
    selected.extend(select_extra_connections(possible, selected, extra_connections, connection_rng))

    result = copy.deepcopy(plan)
    for pair in selected:
        keys = possible[pair]
        key = keys[0]
        if connection_rng is not None and len(keys) > 1:
            key = connection_rng.choice(keys)
        length = plan.get_point(key[0]).distance_to(plan.get_point(key[1]))
        width = minimum
        if maximum > minimum:
            if door_rng is None:
                raise ValueError("Zufallsgenerator für Türbreite fehlt.")
            space = length - 2 * min_clearance
            if fixed is not None:
                space = 2 * (min(fixed, length - fixed) - min_clearance)
            width = door_rng.uniform(minimum, max(minimum, min(maximum, space)))
        center = choose_door_position(length, width, min_clearance, door_position_mode, position, door_rng)
        opening_id = f"O{len(result.openings) + 1:03d}"
        add_opening(result, opening_id, key, center, width, min_clearance=min_clearance)

    errors = validate_floor_plan(result, require_connected=require_connected, min_clearance=min_clearance)
    if errors:
        raise ValueError("\n".join(errors))
    return result
