import math
import random


def _check_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} muss eine Zahl sein.")
    if not math.isfinite(value):
        raise ValueError(f"{name} muss endlich sein.")


def _check_probability(value, name):
    _check_number(value, name)
    if value < 0 or value > 1:
        raise ValueError(f"{name} muss zwischen 0 und 1 liegen.")


class SensorErrors:
    def __init__(self, distance_std=0, distance_bias=0, beam_angle_std_deg=0,
                 beam_angle_bias_deg=0, dropout_probability=0,
                 outlier_probability=0, outlier_distance=0):
        _check_number(distance_std, "Distanzrauschen")
        _check_number(distance_bias, "Distanzversatz")
        _check_number(beam_angle_std_deg, "Winkelrauschen")
        _check_number(beam_angle_bias_deg, "Winkelversatz")
        _check_probability(dropout_probability, "Ausfallwahrscheinlichkeit")
        _check_probability(outlier_probability, "Ausreißerwahrscheinlichkeit")
        _check_number(outlier_distance, "Ausreißergröße")

        if distance_std < 0 or beam_angle_std_deg < 0:
            raise ValueError("Standardabweichung darf nicht negativ sein.")
        if outlier_distance < 0:
            raise ValueError("Ausreißergröße darf nicht negativ sein.")
        if outlier_probability > 0 and outlier_distance == 0:
            raise ValueError("Ausreißergröße muss positiv sein.")

        self.distance_std = distance_std
        self.distance_bias = distance_bias
        self.beam_angle_std_deg = beam_angle_std_deg
        self.beam_angle_bias_deg = beam_angle_bias_deg
        self.dropout_probability = dropout_probability
        self.outlier_probability = outlier_probability
        self.outlier_distance = outlier_distance


def create_error_generators(seed=None):
    if seed is not None:
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ValueError("Ungültiger Seed.")

    source = random.Random(seed)
    generators = {}
    # Die Reihenfolge erhält die bisherigen Zufallsfolgen für den Sensor.
    for name in ("distance", "angle", "dropout", "outlier", "position_x", "position_y", "yaw"):
        generators[name] = random.Random(source.getrandbits(64))
    return generators


def get_distance_error(errors, rng):
    noise = rng.gauss(0, 1) * errors.distance_std
    return errors.distance_bias + noise


def get_beam_angle_error(errors, rng):
    noise = rng.gauss(0, 1) * errors.beam_angle_std_deg
    return errors.beam_angle_bias_deg + noise


def is_dropout(errors, rng):
    return rng.random() < errors.dropout_probability


def get_outlier_error(errors, rng):
    is_outlier = rng.random() < errors.outlier_probability
    # Das Vorzeichen immer ziehen, damit spätere Messungen vergleichbar bleiben.
    sign = rng.choice((-1, 1))
    if is_outlier:
        return sign * errors.outlier_distance
    return 0
