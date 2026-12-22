# [Raumgenerator](../raumgenerator.md) / Varianten und Prüfung

## Drehen, Wand neigen oder Ecke abschrägen

```python
from software.room_generator.generator import generate_room
from software.room_generator.modifications import chamfer_corner, tilt_wall
from software.room_generator.transformations import rotate_floor_plan

plan = generate_room("rectangle")
gedreht = rotate_floor_plan(plan, 30, "V01")
geneigt = tilt_wall(plan, ("P002", "P003"), 10, "V02")
abgeschraegt = chamfer_corner(plan, "R001", "P003", 1, 1, "V03")
```

| Funktion | Parameter | Standard | Werte |
| --- | --- | --- | --- |
| Alle drei | `plan`, `floor_plan_id` | Pflicht | Ausgangsplan und neue ID für die Kopie |
| `rotate_floor_plan` | `angle_deg` | Pflicht | Grad, positiv gegen den Uhrzeigersinn |
| | `center` | `None` | `Vector2(x, y)`, sonst Mitte des umschließenden Rechtecks |
| `tilt_wall` | `wall_key` | Pflicht | Punktpaar einer Wand mit senkrechten Nachbarwänden |
| | `angle_deg` | Pflicht | Größer als −90° und kleiner als 90° |
| `chamfer_corner` | `room_id`, `point_id` | Pflicht | Raum und konvexe Ecke |
| | `distance_before`, `distance_after` | Pflicht | Positive Abstände entlang der beiden Wände in m |
| `tilt_wall`, `chamfer_corner` | `min_wall_length` | `0` | Mindestlänge der Wände in m |

## Zufallsvariante · `generate_random_variant`

```python
from software.room_generator.generator import generate_room
from software.room_generator.variations import generate_random_variant

plan = generate_room("L")
optionen = {"tilt_count": 1, "tilt_angle_deg": [5, 15]}
variante = generate_random_variant(plan, "V04", options=optionen, seed=42)
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `plan` | Pflicht | Ausgangsplan |
| `floor_plan_id` | Pflicht | Neue ID |
| `options` | `None` | Dictionary. Bei mehreren Räumen nur Drehungen, z. B. `{"rotation_deg": [0, 90]}` |
| `seed` | `None` | Ganze Zahl ≥ 0 |
| `max_attempts` | `100` | Ganze Zahl ≥ 1 |

| Schlüssel | Bei `options=None` | Bei fehlendem Schlüssel in `options` | Werte |
| --- | --- | --- | --- |
| `tilt_count` | `[0, 2]` | `0` | Anzahl der Wände oder Bereich |
| `tilt_angle_deg` | `[2, 30]` | `[2, 30]` | Winkelbetrag oder Bereich zwischen 0° und 90°, jeweils exklusiv |
| `tilt_direction` | `"both"` | `"both"` | `"positive"`, `"negative"`, `"both"` |
| `chamfer_count` | `[0, 3]` | `0` | Anzahl der Ecken oder Bereich |
| `chamfer_distance` | `[0.3, 1.5]` | `[0.3, 1.5]` | Positiver Abstand in m oder Bereich |
| `symmetric_chamfers` | `True` | `True` | Gleicher Abstand auf beiden Seiten |
| `rotation_deg` | `[0, 360]` | `0` | Drehwinkel oder Bereich in Grad, auch negativ |

## Gültigkeit und Kennzahlen

```python
from software.room_generator.generator import generate_room
from software.shared.geometry.floor_plan_validation import validate_floor_plan
from software.shared.geometry.floor_plan_metrics import get_floor_plan_metrics

plan = generate_room("L")
print(validate_floor_plan(plan))  # [] bei gültigem Plan
werte = get_floor_plan_metrics(plan, angle_threshold_deg=2)
print(werte["total_area"], werte["manhattan"]["within_threshold"])
```

| `validate_floor_plan` | Standard | Werte |
| --- | --- | --- |
| `plan` | Pflicht | Grundriss |
| `require_connected` | `False` | Erreichbarkeit aller Räume über offene Türen prüfen |
| `min_clearance` | `0.0` | Mindestabstand einer Tür zum Wandende in m |
| `min_wall_length` | `0.0` | Mindestlänge vor Türausschnitt in m |
| `min_room_area` | `0.0` | Mindestfläche je Raum in m² |

| `get_floor_plan_metrics` | Standard | Werte |
| --- | --- | --- |
| `plan` | Pflicht | Grundriss |
| `angle_threshold_deg` | `0` | Zulässige Winkelabweichung von 0° bis 45° |
| `reference_angle_deg` | `None` | Bezugsachse in Grad, sonst aus Metadaten oder Geometrie |

| Ergebnis | Schlüssel |
| --- | --- |
| `werte` | `room_count`, `point_count`, `total_area`, `opening_count`, `open_passage_count` |
| Messgeometrie in `werte` | `measurement_segment_count`, `measurable_wall_length` |
| Wände und Ecken in `werte` | `wall_count`, `interior_wall_count`, `exterior_wall_count`, `total_wall_length`, `min_wall_length`, `corner_count`, `concave_corner_count` |
| `werte["manhattan"]` | `is_manhattan`, `within_threshold`, `reference_angle_deg`, `angle_threshold_deg`, `max_deviation_deg`, `weighted_mean_deviation_deg`, `deviating_wall_count`, `deviating_length_fraction` |
