"""Dataset creation, training, evaluation and prediction for bus arrival times."""
import contextlib, csv, datetime, json, math, os, random, time
import joblib, numpy as np
from sklearn import __version__ as SKV
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from . import world

FEATURES = ["remaining_km", "city_km", "stops_left", "dwell_total_min", "hour", "day_of_week", "weather", "nominal_speed", "current_speed"]
DIR = os.environ.get("ML_DIR") or os.path.join(os.path.dirname(__file__), "artifacts")
META, _MODEL = {}, None
path = lambda f: os.path.join(DIR, f)

@contextlib.contextmanager
def realistic():
    old, world.FLAT = world.FLAT, False
    try: yield
    finally: world.FLAT = old

def make_dataset(n, seed=7):
    """Each row is one 'bus is here, how long until stop X?' situation; the label is the true remaining minutes."""
    rng, rows = random.Random(seed), []
    for _ in range(n):
        length = rng.uniform(15, 170); p = rng.uniform(0, length - 1); end = min(length, p + rng.uniform(1, 160))
        hour, dow = rng.uniform(0, 24), rng.randrange(7)
        wx = rng.choices((0, 1, 2), (.75, .18, .07))[0]
        nominal, dwell = rng.uniform(30, 60), rng.choice((0, 0, 1, 2, 3))
        stops = max(0, round(rng.gauss((end - p) / 12, 1)))
        t, km = 0.0, p
        while km < end - 1e-9:                      # drive 4 km chunks; traffic changes as the clock moves on
            nxt = min(end, km + 4); c = world.city_len(km, nxt, length)
            tf = world.traffic((hour + t / 60) % 24, dow) * world.WEATHER[wx]
            t += ((c / world.CITY + (nxt - km - c)) / (nominal * tf)) * 60; km = nxt
        truth = (t + stops * dwell) * rng.lognormvariate(0, .05) + rng.expovariate(1 / .8)   # noise and small random delays
        cur = nominal * (world.CITY if world.city_len(p, p + .1, length) > .05 else 1) * world.traffic(hour, dow) * world.WEATHER[wx] * rng.lognormvariate(0, .04)
        rows.append([end - p, world.city_len(p, end, length), stops, stops * dwell, hour, dow, wx, nominal, cur, truth])
    return np.array(rows)

def train(n=30000):
    global META, _MODEL
    with realistic(): data = make_dataset(n)
    os.makedirs(DIR, exist_ok=True)
    with open(path("dataset.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(FEATURES + ["actual_minutes"]); w.writerows(np.round(data, 3))
    X, y = data[:, :-1], data[:, -1]
    Xtr, Xr, ytr, yr = train_test_split(X, y, test_size=.3, random_state=1)
    Xva, Xte, yva, yte = train_test_split(Xr, yr, test_size=.5, random_state=1)
    zoo = {"Linear regression": LinearRegression(), "Random forest": RandomForestRegressor(60, min_samples_leaf=5, n_jobs=-1, random_state=1),
           "Gradient boosting": GradientBoostingRegressor(n_estimators=150, max_depth=3, random_state=1),
           "Hist gradient boosting": HistGradientBoostingRegressor(max_iter=250, random_state=1)}
    rmse = lambda a, b: float(mean_squared_error(a, b) ** .5)
    res = []
    for name, m in zoo.items():
        t0 = time.time(); m.fit(Xtr, ytr); sec = time.time() - t0; pt = m.predict(Xte)
        res.append({"name": name, "val_rmse": rmse(yva, m.predict(Xva)), "mae": round(float(mean_absolute_error(yte, pt)), 2),
                    "rmse": round(rmse(yte, pt), 2), "r2": round(float(r2_score(yte, pt)), 3), "seconds": round(sec, 1)})
    best = min(res, key=lambda r: r["val_rmse"])["name"]; model = zoo[best]; pred = model.predict(Xte)
    base = {"timetable_speed": Xte[:, 0] / Xte[:, 7] * 60 + Xte[:, 3], "current_speed": Xte[:, 0] / Xte[:, 8] * 60 + Xte[:, 3]}
    imp = permutation_importance(model, Xte[:3000], yte[:3000], n_repeats=3, scoring="neg_mean_absolute_error", random_state=1)
    hours = np.floor(Xte[:, 4]).astype(int)
    META = {"trained": datetime.datetime.now().isoformat(timespec="seconds"), "sklearn": SKV, "rows": n, "features": FEATURES, "best": best,
            "split": {"train": len(ytr), "validation": len(yva), "test": len(yte)}, "models": res,
            "baselines": {k: {"mae": round(float(mean_absolute_error(yte, v)), 2), "rmse": round(rmse(yte, v), 2)} for k, v in base.items()},
            "importance": sorted([{"feature": f, "value": round(float(v), 2)} for f, v in zip(FEATURES, imp.importances_mean)], key=lambda d: -d["value"]),
            "scatter": [{"actual": round(float(a), 1), "predicted": round(float(b), 1)} for a, b in list(zip(yte, pred))[:300]],
            "by_hour": [{"hour": h, "ml": round(float(np.abs(pred - yte)[hours == h].mean()), 2), "current_speed": round(float(np.abs(base["current_speed"] - yte)[hours == h].mean()), 2)} for h in range(24) if (hours == h).any()],
            "sample": [dict(zip(FEATURES + ["actual_minutes"], map(lambda v: round(float(v), 2), r))) for r in data[:6]]}
    _MODEL = model; joblib.dump(model, path("model.joblib")); json.dump(META, open(path("meta.json"), "w"))

def load():
    global META, _MODEL
    try:
        meta = json.load(open(path("meta.json"))); assert meta["sklearn"] == SKV
        _MODEL, META = joblib.load(path("model.joblib")), meta
    except Exception:
        print("Training the arrival-time model (first run, about a minute)...", flush=True); train()

def retrain(rows=30000): train(rows); return summary()
def predict(rows): return np.maximum(0.5, _MODEL.predict(np.array(rows, dtype=float)))
def name(): return META["best"]
def summary():
    b = next(m for m in META["models"] if m["name"] == META["best"])
    return {"mae": b["mae"], "rmse": b["rmse"], "r2": b["r2"], "baseline_mae": META["baselines"]["current_speed"]["mae"], "model": META["best"], "data": "synthetic"}
