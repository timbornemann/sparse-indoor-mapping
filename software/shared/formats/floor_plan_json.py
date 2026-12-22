import json
import math
from pathlib import Path

from software.shared.geometry.floor_plan_validation import require_valid_floor_plan


FORMAT_VERSION = 1


def _copy_settings(settings, label):
    if not isinstance(settings, dict):
        raise ValueError(f"Dictionary für {label} erwartet.")
    return _copy_value(settings)


def _copy_value(value):
    if isinstance(value, dict):
        result = {}
        for key, entry in value.items():
            if not isinstance(key, str):
                raise ValueError("Parameternamen müssen Texte sein.")
            result[key] = _copy_value(entry)
        return result

    if isinstance(value, list):
        entries = []
        for entry in value:
            entries.append(_copy_value(entry))
        return entries

    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ValueError("Ungültiger JSON-Wert.")


def floor_plan_to_dict(plan):
    require_valid_floor_plan(plan)
    data = {
        "format_version": FORMAT_VERSION,
        "unit": "m",
        "floor_plan_id": plan.floor_plan_id,
        "metadata": _copy_settings(plan.metadata, "metadata"),
        "generation_parameters": _copy_settings(plan.generation_parameters, "generation_parameters"),
        "points": [],
        "rooms": [],
        "openings": [],
    }

    for point_id, point in plan.points.items():
        data["points"].append({"id": point_id, "x": point.x, "y": point.y})

    for room in plan.rooms.values():
        data["rooms"].append({
            "id": room.room_id,
            "point_ids": list(room.point_ids),
            "name": room.name,
        })

    for opening in plan.openings.values():
        data["openings"].append({
            "id": opening.opening_id,
            "wall_key": list(opening.wall_key),
            "position": opening.position,
            "width": opening.width,
            "is_open": opening.is_open,
        })
    return data


def save_floor_plan(plan, path):
    data = floor_plan_to_dict(plan)
    text = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    Path(path).write_text(text + "\n", encoding="utf-8")
