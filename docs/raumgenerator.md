# Raumgenerator

[Mehrräume und Türen](raumgenerator/mehrraum.md) · [Varianten und Prüfung](raumgenerator/varianten.md) · [Speichern und Datensätze](raumgenerator/speichern.md)

## Raumklasse wählen · `generate_floor_plan`

```python
from software.room_generator.room_classes import generate_floor_plan
from software.visualization.floor_plan_svg import save_floor_plan_svg

plan = generate_floor_plan("B", floor_plan_id="B01", shape="U", seed=42)
save_floor_plan_svg(plan, "B01.svg")
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `room_class` | Pflicht | `"A"` bis `"E"` |
| `floor_plan_id` | `"FP0001"` | Grundriss-ID als Text |
| `seed` | `None` | Ganze Zahl ≥ 0. Bei `None` automatisch erzeugt und gespeichert |
| `shape` | `None` | Automatisch oder eine Form der gewählten Klasse |

| Klasse | Grundriss | Erlaubte Vorgabe für `shape` |
| --- | --- | --- |
| `A` | Rechteck, 3–10 m je Seite | `"rectangle"` |
| `B` | Rechtwinkliger Einzelraum, 4–12 m je Außenmaß | `"L"`, `"T"`, `"U"`, `"Z"` |
| `C` | 2–6 rechteckige Räume, optional mit Flur | Nur `None` |
| `D` | Einzelraum mit geneigter Wand oder abgeschrägter Ecke | Alle Formen aus A und B |
| `E` | 2–6 Räume mit mindestens einer Schrägen | Nur `None` |

## Einzelraum nach Maß · `generate_room`

```python
from software.room_generator.generator import generate_room

masse = {"width": 8, "depth": 6, "cutout_width": 4, "cutout_depth": 3}
plan = generate_room("L", dimensions=masse, floor_plan_id="L01")
print(plan.get_total_area())  # 36.0 m²
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `shape` | Pflicht | `"rectangle"`, `"Rechteck"`, `"L"`, `"T"`, `"U"`, `"Z"`, auch kleingeschrieben |
| `dimensions` | `None` | Positive Maße in m, einzeln oder als Bereich, z. B. `{"width": [5, 8]}` |
| `floor_plan_id` | `"FP0001"` | Grundriss-ID als Text |
| `name` | `None` | Raumname |
| `seed` | `None` | Ganze Zahl ≥ 0. Mit Seed werden fehlende Maße zufällig gewählt |
| `limits` | `None` | Grenzen als Dictionary, z. B. `{"min_area": 20}` |
| `max_attempts` | `100` | Ganze Zahl ≥ 1 |

| Form | Schlüssel in `dimensions` | Standardwerte |
| --- | --- | --- |
| Alle | `width`, `depth` | 8 × 6 m, bei Zufall je 3–10 m für fehlende Maße |
| `L` | `cutout_width`, `cutout_depth` oben rechts | Breite / 2, Tiefe / 2 |
| `T` | `left_cutout_width`, `right_cutout_width`, `stem_depth` ab unten | Je Breite / 4, Tiefe / 2 |
| `U` | `notch_offset` ab links, `notch_width`, `notch_depth` ab oben | Breite / 4, Breite / 2, Tiefe / 2 |
| `Z` | `left_offset` unten, `right_offset` oben, `split_height` ab unten | Je Breite / 4, Tiefe / 2 |

| `limits` | Standard | Bedeutung |
| --- | --- | --- |
| `min_area` | `0` | Mindestfläche in m² |
| `max_area` | `None` | Höchstfläche in m², bei zufälligen L/T/U/Z größer als `min_area` |
| `min_wall_length` | `0` | Kürzeste erlaubte Wand in m |
| `min_section_width` | `0` | Mindestbreite für Stege und Durchgänge in m |
| `max_aspect_ratio` | `None` | Längere durch kürzere Außenseite, mindestens 1 |

## Eigene Eckpunkte · `create_floor_plan`

```python
from software.room_generator.generator import create_floor_plan
from software.shared.geometry.vector import Vector2

punkte = [Vector2(0, 0), Vector2(6, 0), Vector2(6, 3), Vector2(0, 5)]
plan = create_floor_plan(punkte, "F01", name="Büro")
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `points` | Pflicht | Mindestens drei `Vector2(x, y)` in Umlaufrichtung, ohne Wiederholung des Startpunkts |
| `floor_plan_id` | Pflicht | Grundriss-ID als Text |
| `name` | `None` | Raumname |
