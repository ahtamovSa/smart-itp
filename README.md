# Smart Building

A modular system that watches over the subsystems of a building. An AI supervisor
learns what normal operation looks like, raises an alarm when something deviates and
explains the likely cause. **The AI only watches: it never sends commands to equipment.**
If it fails, the reliable automation (PLC, PI/PID control) keeps working as before.

```
Sensors -> PLC with PI/PID control -> valves, pumps, ...   (reliable, certified automation)
   |
   +----> AI supervisor -> alarm + likely cause -> operator
```

## Modules

| Module | Status |
|--------|--------|
| Heating (individual heating substation, ITP) | done: simulation + AI supervisor |
| Water supply (booster pump station) | done: simulation + AI supervisor + night-flow balance |
| Electricity | planned |
| Lighting | planned |
| Ventilation | planned |
| Fire safety (early warning only, never control) | planned |
| Emergency situations | the common **alarm center** collects alarms of all modules |

## Architecture

```
app.py                  web app (Streamlit): building overview, alarm center, one tab per module
evaluate.py             checks every module: false alarms and detection delay
core/
  base.py               module interface (BuildingModule), Fault, Cause, Panel, Series
  environment.py        shared environment: weather and time of day
  detector.py           generic AI supervisor (learns "normal", raises alarms, names the cause)
  center.py             alarm center: collects alarms of all modules
modules/
  __init__.py           registry of modules
  heating.py            heating module (features, failure modes, texts)
  heating_sim.py        physics of the heating substation
  heating_extras.py     extra tab of the heating module: manual vs automatic control
  water.py              water supply module (features by time of day, failure modes, texts)
  water_sim.py          physics of the pump station and daily water demand
  water_extras.py       extra tab: daily volume and night flow
ui/                     charts, page styles, interface texts (Russian / English)
tests/test_core.py      automatic tests (includes a toy module to prove the core is generic)
```

The core knows nothing about heating. Every module has the same interface, so the
alarm center, the charts and the evaluation work with any module.

## Run

```
pip install -r requirements.txt
python -m streamlit run app.py
```

Checks:

```
python -m unittest -v        # automatic tests
python evaluate.py --plot    # false alarms and detection delay, saves demo.png
```

## How to add a module

1. Create `modules/<name>.py` with a class derived from `BuildingModule` (see `modules/heating.py`):
   * `key`, `icon`, `name`, `faults`, `causes` - texts in Russian and English;
   * `panels()` - which signals to draw (the chart is built automatically);
   * `simulate(env, fault, seed)` - returns a DataFrame with `time_h`, the signals and `fault_active`;
   * `train()` - learns normal behaviour with `GroupedDetector`.
2. Add the class to `REGISTRY` in `modules/__init__.py` (and remove it from `PLANNED`).
3. Run `python -m unittest -v` and `python evaluate.py`.

The module appears in the app by itself: a tab, a card on the building overview, a line in the alarm center.

## Heating module

The AI supervisor uses one statistical model of normal behaviour per subsystem
(mean and covariance, Mahalanobis distance); thresholds are calibrated on separate
normal runs; an alarm needs 6 unusual minutes out of 10.

| Fault | Signal | Median detection time |
|-------|--------|-----------------------|
| Pipe leak | pressure falls steadily | 16-25 min |
| Water hammer | pressure spikes | 11-22 min |
| Return sensor stuck | constant reading, mismatch with expected return temperature | about 31 min |
| Mixing valve stuck | supply temperature does not follow the setpoint | about 78 min (the effect grows slowly) |

Result of `python evaluate.py` on simulated data: no false alarms in 40 normal runs,
all 144 injected faults detected with the correct cause.
An Isolation Forest was tried first, but it missed faults hidden in a single signal,
so it was replaced by the per-subsystem models.

## Water supply module

A booster pump feeds the building; residents draw water by a daily profile. The supervisor
compares flow and pressure with what is normal **for this time of day** (shared environment),
and pump power with what the pump should need for the current flow.

| Fault | Signal | Median detection time |
|-------|--------|-----------------------|
| Network leak | flow above normal for the hour | 34-71 min (small leaks are found mostly at low-demand hours) |
| Pipe burst | pressure drops sharply | 7-8 min |
| Pump wear | more power for the same flow | 23-32 min |
| Unstable pressure control | pressure oscillates | 10-16 min |

Result of `python evaluate.py` on simulated data: no false alarms in 40 normal runs.
Limits found: a leak of severity 0.7 (about 0.56 m3/h) was detected in 9 of 12 runs, and
oscillations weaker than about 0.25 bar (severity below ~0.85) are not flagged.
The "Water balance" tab shows daily volume and minimum night flow against a no-fault baseline.

## Limitations

* All data is simulated. A real deployment needs real sensor data for training and calibration.
* The simulation and the detector were written by the same author, so the results must be confirmed on independent data.
* The savings comparison (manual vs automatic) depends on assumed operator behaviour.
* The AI is an observer. Fire safety and emergency systems must stay certified and independent.

## Roadmap

1. Compare the AI with a plain threshold alarm (show where the threshold stays silent).
2. Electricity module.
3. Lighting and ventilation by occupancy (motion / CO2 sensors, no cameras).
4. Fire safety as an early-warning layer.
5. AI as an advisor: suggests a new setpoint from the weather forecast, the operator decides.
6. Hardware prototype (ESP32 with real sensors) and alarms to Telegram.
