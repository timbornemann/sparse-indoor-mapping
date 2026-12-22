# [Raumgenerator](../raumgenerator.md) / Mehrräume und Türen

## Räume mit Flur · `generate_multi_room_plan`

```python
from software.room_generator.multi_room_generator import generate_multi_room_plan

plan = generate_multi_room_plan(
    width=12, depth=8, room_count=6, floor_plan_id="EG",
    corridor_width=1.5, first_side=2, seed=42
)
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `width` | `10` | Gesamtbreite in m, auch als Bereich `[min, max]` |
| `depth` | `8` | Gesamttiefe in m, auch als Bereich |
| `room_count` | `None` | Anzahl inklusive Flur ab 1, auch als Bereich. Standard 5, bei eigenem `layout` durch Aufteilung festgelegt |
| `floor_plan_id` | `"FP0500"` | Grundriss-ID als Text |
| `layout` | `None` | `Partition` oder einzelne Raum-ID |
| `layout_mode` | `None` | `"fixed"` oder `"random"`. Automatisch zufällig bei Seed, variablem Bereich oder zufälliger Türposition |
| `limits` | `None` | Dictionary, z. B. `{"min_room_area": 8}` |
| `seed` | `None` | Ganze Zahl ≥ 0 |
| `max_attempts` | `100` | Ganze Zahl ≥ 1 |

| Flur und Schrägen · nur benannte Argumente | Standard | Werte |
| --- | --- | --- |
| `corridor_width` | `None` | Breite in m > 0 für Flur `R001`, mindestens 2 Räume, kein eigenes `layout` |
| `corridor_direction` | `"horizontal"` | `"horizontal"` oder `"vertical"` |
| `first_side` | `None` | Zimmer unten bzw. links, 0 bis `room_count - 1`. Standard `(room_count - 1) // 2` |
| `tilts` | `()` | Innenwände als Punktpaar und Winkel, z. B. `[(("P002", "P003"), 10)]` |
| `chamfers` | `()` | Außenecken mit zwei Abständen in m, z. B. `[("R001", "P001", 1, 1)]` |
| `tilt_count` | `0` | Anzahl zusätzlich geneigter Innenwände |
| `tilt_angle_deg` | `10` | Winkelbetrag bei automatischer Neigung größer als 0° und kleiner als 90° |
| `chamfer_count` | `0` | Anzahl zusätzlich abgeschrägter Außenecken |
| `chamfer_distance` | `0.75` | Abstand in m je Seite |
| `rotation_deg` | `0` | Drehung des gesamten Plans in Grad |

| `limits` | Standard | Bedeutung |
| --- | --- | --- |
| `min_total_area`, `max_total_area` | `0`, `None` | Gesamtfläche in m² |
| `min_room_area`, `max_room_area` | `6`, `None` | Fläche pro Raum in m², auch für den Flur |
| `min_room_width`, `min_room_depth` | `2`, `2` | Mindestbreite und -tiefe in m, außer Flur |
| `max_room_aspect_ratio` | `4` | Seitenverhältnis ≥ 1 oder `None`, außer Flur |
| `min_wall_length` | `0.5` | Wandlänge in m vor dem Türausschnitt |

## Eigene Aufteilung · `Partition`

```python
from software.room_generator.layout import Partition
from software.room_generator.multi_room_generator import generate_multi_room_plan

schnitt = Partition("vertical", "A", "B", position=4)
plan = generate_multi_room_plan(width=10, depth=8, layout=schnitt, pairs=[("A", "B")])
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `direction` | Pflicht | `"vertical"` links/rechts oder `"horizontal"` unten/oben |
| `first`, `second` | Pflicht | Je eine Raum-ID oder weitere `Partition` |
| `position` | `None` | Absolute x- bzw. y-Koordinate in m |
| `ratio` | `None` | Anteil des ersten Bereichs, `0 < ratio < 1`, alternativ zu `position` |

## Türen bei `generate_multi_room_plan` und `create_room_connections`

```python
from software.room_generator.connections import create_room_connections
from software.room_generator.multi_room_generator import generate_multi_room_plan

basis = generate_multi_room_plan(room_count=3, require_connected=False)
plan = create_room_connections(basis, door_width=1)
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `door_width` | `0.9` | Breite in m, auch als Bereich |
| `min_clearance` | `0.3` | Mindestabstand vom Türrand zum Wandende in m |
| `extra_connections` | `0` | Zusätzliche Türen ab 0, bei `generate_multi_room_plan` auch als Bereich |
| `door_position_mode` | `"centered"` | `"centered"`, `"fixed"`, `"relative"` oder `"random"` |
| `position` | `None` | `"fixed"` in m ab kleinerer Punkt-ID, `"relative"` von 0 bis 1 im zulässigen Bereich der Türmitte |
| `pairs` | `None` | Gewünschte Raumpaare, z. B. `[("A", "B")]` |
| `require_connected` | `True` | Alle Räume erreichbar. `False` ohne Paare und Extras ergibt einen Plan ohne Türen |

| Nur `create_room_connections` | Standard | Werte |
| --- | --- | --- |
| `plan` | Pflicht | Grundriss ohne Öffnungen |
| `connection_rng` | `None` | `random.Random` für Paare und Wände |
| `door_rng` | `None` | `random.Random` für variable Türbreiten und zufällige Positionen |

## Einzelne Tür setzen · `add_opening`

```python
from software.room_generator.multi_room_generator import generate_multi_room_plan
from software.shared.geometry.openings import add_opening

plan = generate_multi_room_plan(width=8, depth=4, room_count=2, require_connected=False)
add_opening(plan, "O001", ("P002", "P003"), position=2, width=1)
```

| Parameter | Standard | Werte |
| --- | --- | --- |
| `plan` | Pflicht | Grundriss, wird direkt geändert |
| `opening_id` | Pflicht | Eindeutige Öffnungs-ID |
| `wall_key` | Pflicht | Punktpaar des Wandabschnitts |
| `position` | Pflicht | Türmitte in m ab der kleineren Punkt-ID |
| `width` | Pflicht | Breite in m > 0 |
| `is_open` | `True` | `False` für eine geschlossene Tür |
| `min_clearance` | `0.0` | Mindestabstand zum Wandende in m |
