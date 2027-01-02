"""Registry of the modules of the Smart Building system.

To connect a new module, import its class and add it to REGISTRY.
Modules that are only planned are listed in PLANNED (shown greyed out in the app).
"""
from modules.heating import HeatingModule

REGISTRY = [HeatingModule]

# (key, icon, {lang: name}) - subsystems from the project plan that are not built yet
PLANNED = [
    ("water", "💧", {"ru": "Подача воды", "en": "Water supply"}),
    ("electricity", "⚡", {"ru": "Электроэнергия", "en": "Electricity"}),
    ("lighting", "💡", {"ru": "Освещение", "en": "Lighting"}),
    ("ventilation", "🌬️", {"ru": "Вентиляция", "en": "Ventilation"}),
    ("fire", "🧯", {"ru": "Пожарная безопасность (раннее предупреждение)",
                    "en": "Fire safety (early warning)"}),
]


def load_modules(seed: int = 0):
    """Create and train all registered modules."""
    return [cls().train(seed) for cls in REGISTRY]
