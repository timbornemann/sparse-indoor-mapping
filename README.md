# sparse-indoor-mapping

Research project on 2D indoor mapping with sparse LiDAR/ToF measurements, comparing mapping algorithms and evaluating the impact of pose estimation errors on map accuracy.

## Repository layout

| Directory | Purpose |
| --- | --- |
| `data/` | Raw measurements, reference geometry and simulated measurements |
| `docs/` | Technical documentation for the system and its use |
| `experiments/` | Experiment configurations (`configs/`) and measurement protocols (`protocols/`) |
| `firmware/esp32/` | Firmware for the prototype |
| `hardware/` | Schematics and materials |
| `results/` | run(series), figures and summary tables |
| `software/` | Simulation (`simulation/`), mapping (`mapping/`), evaluation (`analysis/`) and automated experiment runs (`benchmark/`) |
| `thesis/` | LaTeX manuscript, bibliography and figures used in the thesis |

## License

The software and firmware are licensed under the
GNU General Public License v3.0 (GPL-3.0).

The thesis and its LaTeX source files are excluded
from this license. All rights reserved.
