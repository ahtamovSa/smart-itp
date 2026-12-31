# Smart ITP Monitor

AI supervisor for an individual heating substation (ITP).
Project for KIMEP AI Challenge 2026.

## Problem

In older heating substations the supply temperature is adjusted manually,
often 1-2 days after the weather changes. In spring and autumn this causes
**overheating** and wasted heat. Pressure problems (leaks, water hammer)
are usually noticed only after a pipe has already failed.

## Idea

Keep the reliable classical automation (PLC, PI/PID control, valves, pumps)
and add an **AI supervisor on top** that only watches and explains:

```
Sensors -> PLC with PI/PID control -> valve and pumps
   |
   +----> AI supervisor -> alarm + likely cause -> operator
```

The AI never sends commands to the equipment. If it fails, the substation
keeps working exactly as before.

## What is in this repository

| File | What it does |
|------|--------------|
| `simulation.py` | Simulator: building, radiators, mixing valve, PI controller, weather, sensor noise, fault injection |
| `anomaly.py` | AI supervisor: learns normal operation, raises alarms, explains the likely cause |
| `app.py` | Web app (Streamlit) to inject faults and watch the AI react |
| `evaluate.py` | Automatic check: false alarms and detection delay |
| `charts.py` | Charts in one consistent style (validated colour palette) |
| `theme.py` | Page styles and small HTML helpers (cards, status banner, diagram) |
| `i18n.py`, `i18n_extra.py` | Interface texts in Russian and English |
| `.streamlit/config.toml` | Light theme and Streamlit settings |

## Run

```
pip install -r requirements.txt
python -m streamlit run app.py
```

Check the AI supervisor without the web app:

```
python evaluate.py --plot
```

## Faults the AI detects

| Fault | Signal | Typical detection time |
|-------|--------|------------------------|
| Pipe leak | pressure falls steadily | 15-20 min |
| Water hammer | pressure spikes | 10-25 min |
| Return sensor stuck | constant reading, mismatch with expected return temperature | about 30 min |
| Mixing valve stuck | supply temperature does not follow the setpoint | 1-2 h (the effect grows slowly) |

Result of `evaluate.py` on simulated data: no false alarms in 40 normal runs,
all 144 injected faults detected with the correct cause.

## How the AI works

1. Engineered features describe each subsystem (pressure level and trend,
   pressure spikes, setpoint tracking error, behaviour of the return sensor).
2. For each group of features a statistical model of normal behaviour is learned
   (mean and covariance, Mahalanobis distance). A regression model learns the
   expected return temperature from the supply temperature.
3. Alarm thresholds are calibrated on separate normal runs.
4. An alarm needs 6 unusual minutes out of 10, which filters sensor noise.
5. Each model is tied to one failure mode, so every alarm has an explanation.

An Isolation Forest was tried first, but it missed faults hidden in a single
signal, so it was replaced by the per-subsystem models.

## Limitations

* All data is simulated. A real deployment needs real sensor data for training and calibration.
* The savings comparison (manual vs automatic) depends on assumed operator behaviour.
* The AI is an observer. Fire safety and emergency systems must stay certified and independent.

## Roadmap

1. AI as an advisor: suggests a new setpoint from the weather forecast, the operator decides.
2. Limited control of the setpoint inside hard limits enforced by the PLC.
3. More modules: water, electricity, ventilation and lighting ("Smart Building").
