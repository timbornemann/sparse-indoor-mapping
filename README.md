# sparse-indoor-mapping

Research project on 2D indoor mapping with sparse LiDAR/ToF measurements, comparing mapping algorithms and evaluating the impact of pose estimation errors on map accuracy.

## Repository layout

| Directory | Purpose |
| --- | --- |
| `data/` | Real and simulated measurements, reference floor plans and exact simulated readings |
| `docs/` | Technical documentation|
| `experiments/` | Reusable configurations (`configs/`) and measurement protocols (`protocols/`) |
| `firmware/esp32/` | Firmware for the prototype |
| `hardware/` | Schematics and materials |
| `results/` | Experiment runs, figures and summary tables |
| `software/` | Room generation, sensor simulation, reconstruction, evaluation, experiment control and visualization|
| `thesis/` | LaTeX manuscript, bibliography and figures used in the thesis |

## License

The software and firmware are licensed under the
GNU General Public License v3.0 (GPL-3.0).

The thesis and its LaTeX source files are excluded
from this license. All rights reserved.
