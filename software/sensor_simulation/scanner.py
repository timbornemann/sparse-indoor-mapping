import math

from software.sensor_simulation.measurement import Measurement, ReferenceMeasurement
from software.sensor_simulation.pose import Pose, is_valid_position
from software.sensor_simulation.raycasting import cast_ray, get_ray_length
from software.shared.geometry.floor_plan_validation import require_valid_floor_plan
from software.shared.geometry.openings import build_measurement_geometry
from software.shared.geometry.tolerance import LENGTH_TOLERANCE


def _check_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} muss eine Zahl sein.")
    if not math.isfinite(value):
        raise ValueError(f"{name} muss endlich sein.")


def _check_range(min_range, max_range):
    _check_number(min_range, "Mindestreichweite")
    if min_range < 0:
        raise ValueError("Mindestreichweite darf nicht negativ sein.")

    if max_range is not None:
        _check_number(max_range, "Maximalreichweite")
        if max_range < min_range:
            raise ValueError("Maximalreichweite zu klein.")


def measure(segments, pose, measurement_id, timestamp, min_range=0, max_range=None,
            ray_length=None):
    if not isinstance(pose, Pose):
        raise ValueError("Ungültige Sensorpose.")
    _check_range(min_range, max_range)

    # Auch ein zu naher Treffer verdeckt die nächste Wand.
    hit = cast_ray(segments, pose.position, pose.yaw_deg, ray_length)
    distance = None
    if hit is None:
        status = "no_hit"
    elif hit.distance < min_range - LENGTH_TOLERANCE:
        status = "too_close"
    elif max_range is not None and hit.distance > max_range + LENGTH_TOLERANCE:
        status = "too_far"
    else:
        status = "valid"
        distance = hit.distance

    measurement = Measurement(measurement_id, timestamp, pose, distance, status)
    reference = ReferenceMeasurement(measurement_id, timestamp, pose, pose.yaw_deg, hit)
    return measurement, reference


def scan_stationary(plan, position, start_angle_deg=0, scan_angle_deg=360,
                    angle_step_deg=5, frequency_hz=20, min_range=0, max_range=None):
    _check_number(start_angle_deg, "Startwinkel")
    _check_number(scan_angle_deg, "Scanwinkel")
    _check_number(angle_step_deg, "Winkelschritt")
    _check_number(frequency_hz, "Messfrequenz")
    if scan_angle_deg <= 0 or scan_angle_deg > 360:
        raise ValueError("Scanwinkel muss über 0° und höchstens 360° sein.")
    if angle_step_deg <= 0:
        raise ValueError("Winkelschritt muss positiv sein.")
    if frequency_hz <= 0:
        raise ValueError("Messfrequenz muss positiv sein.")
    _check_range(min_range, max_range)

    require_valid_floor_plan(plan)
    segments = build_measurement_geometry(plan)
    if not is_valid_position(plan, position, segments):
        raise ValueError("Ungültige Sensorposition.")

    ray_length = None
    if segments:
        ray_length = get_ray_length(segments)
        # Bei offenen Außenwänden können alle Segmente weit vom Sensor entfernt sein.
        distance_to_start = position.distance_to(segments[0].start)
        if distance_to_start > ray_length / 2:
            ray_length += distance_to_start

    measurements = []
    references = []
    steps = scan_angle_deg / angle_step_deg
    if not math.isfinite(steps):
        raise ValueError("Winkelschritt zu klein.")

    for index in range(math.ceil(steps)):
        offset = index * angle_step_deg
        # Der Endwinkel gehört schon zum nächsten Scan.
        if math.isclose(offset, scan_angle_deg, rel_tol=1e-14):
            break

        pose = Pose(position, start_angle_deg + offset)
        timestamp = index / frequency_hz
        measurement, reference = measure(
            segments, pose, index + 1, timestamp, min_range, max_range, ray_length
        )
        measurements.append(measurement)
        references.append(reference)

    return measurements, references
