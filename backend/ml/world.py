"""The simulated road world. Both the bus simulator and the training data use these rules,
so the model learns exactly what the portal's buses experience."""
import math, os

FLAT = os.environ.get("WORLD") == "flat"        # tests only: no traffic or city effects
CITY, WEATHER = 0.6, (1.0, 0.88, 0.72)          # city streets run at 60% speed; clear, rain, heavy rain
CITY_START, CITY_END = 8.0, 12.0                # first 8 km and last 12 km of a route are city roads

def traffic(hour, dow):
    """Speed multiplier. Weekday rush hours (about 8:30 and 18:00) slow buses by up to 38%."""
    if FLAT: return 1.0
    peak = max(math.exp(-((hour - 8.5) / 1.2) ** 2), math.exp(-((hour - 18) / 1.5) ** 2))
    return 1 - 0.38 * peak * (0.5 if dow >= 5 else 1)

def city_len(a, b, length):
    """Kilometres of [a, b] that lie on city roads."""
    if FLAT: return 0.0
    ov = lambda lo, hi: max(0.0, min(b, hi) - max(a, lo))
    return ov(0, CITY_START) + ov(max(CITY_START, length - CITY_END), length)
