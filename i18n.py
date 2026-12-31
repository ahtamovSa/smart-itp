"""Interface texts (Russian / English) for the Smart ITP Monitor app.

The detector in anomaly.py always returns English cause strings; they are
translated here only for display, so the logic does not depend on the language.
"""

LANGS = {"ru": "Русский", "en": "English"}

FAULT_LABELS = {
    "ru": {
        "none": "Нет - нормальная работа",
        "leak": "Утечка в трубе (давление падает)",
        "hammer": "Гидроудар (скачки давления)",
        "sensor_stuck": "Датчик обратки завис",
        "valve_stuck": "Смесительный клапан завис",
    },
    "en": {
        "none": "None - normal operation",
        "leak": "Pipe leak (pressure falls steadily)",
        "hammer": "Water hammer (pressure spikes)",
        "sensor_stuck": "Return temperature sensor stuck",
        "valve_stuck": "Mixing valve stuck",
    },
}

# English cause (from anomaly.py) -> (full text, short text)
CAUSES_RU = {
    "Pressure is falling steadily - possible pipe leak":
        ("Давление стабильно падает - возможна утечка в трубе", "возможна утечка в трубе"),
    "Pressure spikes - possible water hammer":
        ("Скачки давления - возможен гидроудар", "возможен гидроудар"),
    "Supply temperature does not follow the setpoint - possible valve / actuator fault":
        ("Температура подачи не следует за уставкой - возможна неисправность клапана / привода",
         "возможна неисправность клапана / привода"),
    "Return temperature sensor reads a constant value - possible sensor failure":
        ("Датчик обратки показывает постоянное значение - возможен отказ датчика",
         "возможен отказ датчика обратки"),
    "Unusual combination of signals":
        ("Необычное сочетание сигналов - осмотрите пункт", "необычное сочетание сигналов"),
}


def cause_text(cause: str, lang: str, short: bool = False) -> str:
    """Translate a cause string from the detector for display."""
    if lang == "ru" and cause in CAUSES_RU:
        return CAUSES_RU[cause][1 if short else 0]
    return cause.split(" - ")[-1] if short else cause


TEXT = {
    "ru": {
        "page_title": "Умный ИТП-монитор",
        "title": "🔥 Умный ИТП-монитор",
        "caption": "AI-наблюдатель за индивидуальным тепловым пунктом. AI только следит и объясняет - "
                   "оборудованием по-прежнему управляют ПЛК и ПИД-регуляторы.",
        "training": "Обучаем AI-наблюдателя на данных нормальной работы...",
        "language": "Язык",
        "scenario": "Сценарий",
        "mean_temp": "Средняя температура на улице, °C",
        "mean_temp_help": "Весна / осень: сезон, когда ручное управление перегревает здания.",
        "drift": "Тренд погоды, °C в сутки",
        "seed": "Номер погоды (seed)",
        "inject": "Внести неисправность",
        "fault_type": "Тип неисправности",
        "fault_start": "Неисправность начинается на часе",
        "fault_duration": "Длительность, часов",
        "severity": "Сила",
        "tab_monitor": "AI-монитор",
        "tab_savings": "Экономия: ручное и автоматическое",
        "tab_about": "Как это работает",
        "status": "Статус",
        "normal": "✅ Норма",
        "alarm": "🚨 ТРЕВОГА",
        "first_alarm": "Первая тревога",
        "delay": "Задержка обнаружения",
        "false_alarm": "ложная тревога",
        "minutes": "мин",
        "cause": "Вероятная причина",
        "not_detected": "Неисправность внесена, но она недостаточно влияет на процесс, чтобы её обнаружить. "
                        "Увеличьте силу или выберите другой час начала.",
        "supply": "Температура подачи",
        "return": "Температура обратки",
        "setpoint": "Уставка (отопительный график)",
        "outdoor": "Температура на улице",
        "temperature": "Температура, °C",
        "pressure": "Давление, бар",
        "level": "Уровень аномалии\n(1 = порог тревоги)",
        "time_h": "Время, часы",
        "plot_title": "Серый = внесённая неисправность (истина)   Красный = тревога AI",
        "alarm_log": "Журнал тревог",
        "no_alarms": "Тревог нет.",
        "col_start": "начало",
        "col_end": "конец",
        "col_duration": "длительность, мин",
        "col_cause": "вероятная причина",
        "day": "День",
        "savings_intro": "Одна и та же погода, без неисправностей. **Ручной режим**: оператор подстраивает температуру подачи "
                         "лишь раз в несколько часов и закладывает запас. **Автоматический**: погодное регулирование с ПИ-регулятором.",
        "period": "Оператор подстраивает раз в, часов",
        "margin": "Запас оператора, °C",
        "heat_manual": "Тепло, ручной режим",
        "heat_auto": "Тепло, автоматический",
        "difference": "Разница",
        "overheat": "Часов перегрева (ручной)",
        "kwh": "кВт·ч",
        "indoor": "Температура в здании, °C",
        "supply_t": "Температура подачи, °C",
        "manual": "Ручной",
        "auto": "Автоматический",
        "savings_note": "Результат симуляции при заданных допущениях (модель здания, поведение оператора). "
                        "Если разница отрицательна, ручной режим потратил меньше тепла, потому что в здании было слишком холодно.",
        "about": """
### Проблема
В старых тепловых пунктах (ИТП) температуру подачи часто меняют вручную, через 1-2 дня после смены погоды.
Весной и осенью из-за этого здания **перегреваются**, а тепло тратится впустую; проблемы с давлением
(утечки, гидроудары) замечают, только когда труба уже вышла из строя.

### Архитектура
```
Датчики -> ПЛК с ПИ / ПИД-регулированием -> клапан и насосы   (надёжная сертифицированная автоматика)
   |
   +----> AI-наблюдатель -> тревога + вероятная причина -> оператор   (только наблюдает, команд не даёт)
```

### Что делает AI-наблюдатель
* **Учится нормальной работе** по данным - отдельная статистическая модель на каждую подсистему
  (уровень и тренд давления, скачки давления, отработка уставки, датчик обратки).
* **Поднимает тревогу**, когда подсистема несколько минут подряд выходит за пределы нормы.
* **Объясняет вероятную причину** - каждая модель привязана к одному виду отказа.
* Обученная модель ожидаемой температуры обратки замечает **зависший датчик**,
  который обычный порог никогда бы не заметил.

### Принцип безопасности
У AI нет управления оборудованием. Если AI откажет, ПЛК продолжит работать как раньше.
Дальше: AI как *советник* (предлагает новую уставку по прогнозу погоды) и только после долгих
испытаний на реальных объектах - ограниченное управление в жёстких пределах, заданных ПЛК.

### Ограничения
Все данные здесь смоделированы. Для реального внедрения нужны данные настоящего теплового пункта
для обучения и калибровки.
""",
    },
    "en": {
        "page_title": "Smart ITP Monitor",
        "title": "🔥 Smart ITP Monitor",
        "caption": "AI supervisor for an individual heating substation. The AI only watches and explains - "
                   "the PLC and PID controllers keep running the equipment.",
        "training": "Training the AI supervisor on normal operation data...",
        "language": "Language",
        "scenario": "Scenario",
        "mean_temp": "Average outdoor temperature, °C",
        "mean_temp_help": "Spring / autumn: the season where manual control overheats buildings.",
        "drift": "Weather trend, °C per day",
        "seed": "Weather seed",
        "inject": "Inject a fault",
        "fault_type": "Fault type",
        "fault_start": "Fault starts at hour",
        "fault_duration": "Fault duration, hours",
        "severity": "Severity",
        "tab_monitor": "AI monitor",
        "tab_savings": "Savings: manual vs automatic",
        "tab_about": "How it works",
        "status": "Status",
        "normal": "✅ Normal",
        "alarm": "🚨 ALARM",
        "first_alarm": "First alarm",
        "delay": "Detection delay",
        "false_alarm": "false alarm",
        "minutes": "min",
        "cause": "Likely cause",
        "not_detected": "A fault was injected, but it did not disturb the process enough to be detected. "
                        "Try a larger severity or a different start hour.",
        "supply": "Supply temperature",
        "return": "Return temperature",
        "setpoint": "Setpoint (heating curve)",
        "outdoor": "Outdoor temperature",
        "temperature": "Temperature, °C",
        "pressure": "Pressure, bar",
        "level": "Anomaly level\n(1 = alarm limit)",
        "time_h": "Time, hours",
        "plot_title": "Grey = injected fault (ground truth)   Red = AI alarm",
        "alarm_log": "Alarm log",
        "no_alarms": "No alarms.",
        "col_start": "start",
        "col_end": "end",
        "col_duration": "duration, min",
        "col_cause": "likely cause",
        "day": "Day",
        "savings_intro": "Same weather, no faults. **Manual**: an operator re-adjusts the supply temperature only "
                         "every few hours and keeps a safety margin. **Automatic**: weather compensation with a PI controller.",
        "period": "Operator re-adjusts every, hours",
        "margin": "Operator safety margin, °C",
        "heat_manual": "Heat, manual",
        "heat_auto": "Heat, automatic",
        "difference": "Difference",
        "overheat": "Overheated hours (manual)",
        "kwh": "kWh",
        "indoor": "Indoor temperature, °C",
        "supply_t": "Supply temperature, °C",
        "manual": "Manual",
        "auto": "Automatic",
        "savings_note": "Simulation result under the assumptions above (building model, operator behaviour). "
                        "A negative difference means the manual mode used less heat because the building was too cold.",
        "about": """
### Problem
In older heating substations (ITP) the supply temperature is often adjusted by hand, 1-2 days
after the weather changes. In spring and autumn this means **overheating** and wasted heat;
pressure problems (leaks, water hammer) are noticed only when a pipe has already failed.

### Architecture
```
Sensors  ->  PLC with PI / PID control  ->  valve and pumps      (reliable, certified automation)
   |
   +----->  AI supervisor  ->  alarm + likely cause -> operator   (watches only, no commands)
```

### What the AI supervisor does
* **Learns normal operation** from data - one statistical model per subsystem
  (pressure level and trend, pressure spikes, setpoint tracking, return-temperature sensor).
* **Raises an alarm** when a subsystem leaves its normal behaviour for several minutes in a row.
* **Explains the likely cause** - every model is tied to one failure mode.
* A learned model of the expected return temperature spots a **frozen sensor**
  that a simple threshold would never notice.

### Safety principle
The AI has no control over equipment. If the AI fails, the PLC keeps working exactly as before.
Next steps: AI as an *advisor* (suggests a new setpoint from the weather forecast), and only after
long real-world testing - limited control inside hard limits set by the PLC.

### Limitations
All data here is simulated. Real deployment needs real sensor data from a substation for training and calibration.
""",
    },
}


# ---- additional texts (cards, chart labels, diagram) ----
from i18n_extra import EXTRA  # noqa: E402

for _lang, _extra in EXTRA.items():
    TEXT[_lang].update(_extra)
