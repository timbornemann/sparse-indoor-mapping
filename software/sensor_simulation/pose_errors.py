from software.sensor_simulation.pose import Pose
from software.sensor_simulation.sensor_errors import _check_number
from software.shared.geometry.vector import Vector2


class PoseErrors:
    def __init__(self, position_std=0, position_bias_x=0, position_bias_y=0,
                 yaw_std_deg=0, yaw_bias_deg=0, drift_x=0, drift_y=0, yaw_drift_deg_s=0):
        _check_number(position_std, "Positionsrauschen")
        _check_number(position_bias_x, "X-Versatz")
        _check_number(position_bias_y, "Y-Versatz")
        _check_number(yaw_std_deg, "Orientierungsrauschen")
        _check_number(yaw_bias_deg, "Orientierungsversatz")
        _check_number(drift_x, "X-Drift")
        _check_number(drift_y, "Y-Drift")
        _check_number(yaw_drift_deg_s, "Winkeldrift")

        if position_std < 0 or yaw_std_deg < 0:
            raise ValueError("Standardabweichung darf nicht negativ sein.")

        self.position_std = position_std
        self.position_bias_x = position_bias_x
        self.position_bias_y = position_bias_y
        self.yaw_std_deg = yaw_std_deg
        self.yaw_bias_deg = yaw_bias_deg
        self.drift_x = drift_x
        self.drift_y = drift_y
        self.yaw_drift_deg_s = yaw_drift_deg_s


def get_position_error(errors, timestamp, rng_x, rng_y):
    noise_x = rng_x.gauss(0, 1) * errors.position_std
    noise_y = rng_y.gauss(0, 1) * errors.position_std

    error_x = errors.position_bias_x + errors.drift_x * timestamp + noise_x
    error_y = errors.position_bias_y + errors.drift_y * timestamp + noise_y
    return Vector2(error_x, error_y)


def get_yaw_error(errors, timestamp, rng):
    noise = rng.gauss(0, 1) * errors.yaw_std_deg
    return errors.yaw_bias_deg + errors.yaw_drift_deg_s * timestamp + noise


def get_estimated_pose(true_pose, timestamp, errors, generators):
    if not isinstance(true_pose, Pose):
        raise ValueError("Ungültige Sensorpose.")
    if not isinstance(errors, PoseErrors):
        raise ValueError("Ungültige Posenfehler.")
    _check_number(timestamp, "Zeitpunkt")
    if timestamp < 0:
        raise ValueError("Ungültiger Zeitpunkt.")

    position_error = get_position_error(errors, timestamp, generators["position_x"], generators["position_y"])
    yaw_error = get_yaw_error(errors, timestamp, generators["yaw"])

    position = true_pose.position + position_error
    yaw_deg = true_pose.yaw_deg + yaw_error
    return Pose(position, yaw_deg)
