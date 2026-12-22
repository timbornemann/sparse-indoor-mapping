from software.shared.geometry.floor_plan_validation import require_valid_floor_plan
from software.shared.geometry.manhattan import get_manhattan_metrics
from software.shared.geometry.openings import build_measurement_geometry
from software.shared.geometry.polygon import CornerType, corner_type
from software.shared.geometry.walls import build_walls, get_wall_length


def get_wall_statistics(plan):
    walls = build_walls(plan)
    if not walls:
        raise ValueError("Keine Wände vorhanden.")

    lengths = []
    interior_count = 0
    for wall in walls.values():
        lengths.append(get_wall_length(plan, wall))
        if wall.is_interior():
            interior_count += 1

    return {
        "wall_count": len(walls),
        "interior_wall_count": interior_count,
        "exterior_wall_count": len(walls) - interior_count,
        "total_wall_length": sum(lengths),
        "min_wall_length": min(lengths),
    }


def get_corner_statistics(plan):
    total = 0
    concave = 0
    for room_id in plan.rooms:
        points = plan.get_room_points(room_id)
        for index in range(len(points)):
            previous = points[index - 1]
            current = points[index]
            following = points[(index + 1) % len(points)]
            kind = corner_type(previous, current, following)
            if kind in (CornerType.CONVEX, CornerType.CONCAVE):
                total += 1
            if kind == CornerType.CONCAVE:
                concave += 1

    return {
        "corner_count": total,
        "concave_corner_count": concave,
    }


def get_floor_plan_metrics(plan, angle_threshold_deg=0, reference_angle_deg=None):
    require_valid_floor_plan(plan)
    open_count = 0
    for opening in plan.openings.values():
        if opening.is_open:
            open_count += 1

    segments = build_measurement_geometry(plan)
    measured_length = 0
    for segment in segments:
        measured_length += segment.length()

    result = {
        "room_count": len(plan.rooms),
        "point_count": len(plan.points),
        "total_area": plan.get_total_area(),
        "opening_count": len(plan.openings),
        "open_passage_count": open_count,
        "measurement_segment_count": len(segments),
        "measurable_wall_length": measured_length,
    }
    result.update(get_wall_statistics(plan))
    result.update(get_corner_statistics(plan))
    result["manhattan"] = get_manhattan_metrics(plan, angle_threshold_deg, reference_angle_deg)
    return result
