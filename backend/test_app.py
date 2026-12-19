import json, os, shutil, subprocess, tempfile
ML = tempfile.mkdtemp(); shutil.copytree("ml/artifacts", ML, dirs_exist_ok=True)
os.environ.update(DATABASE_URL="sqlite:///test.db", SECRET_KEY="t"*40, WORLD="flat", ML_DIR=ML)
if os.path.exists("test.db"): os.remove("test.db")
from fastapi.testclient import TestClient
for step in (["upgrade", "head"], ["downgrade", "base"], ["upgrade", "head"]):
    subprocess.run(["alembic", *step], check=True, capture_output=True)
import main
from main import app
from sqlalchemy.orm import Session
main.seed()
with Session(main.engine) as db:
    main.add_user(db, "admin", "Passw0rd1", "admin"); main.add_user(db, "driver1", "Passw0rd1", "driver")
c = TestClient(app)
def h(u, p): return {"Authorization": "Bearer " + c.post("/api/login", json={"username": u, "password": p}).json()["token"]}
a, d = h("admin", "Passw0rd1"), h("driver1", "Passw0rd1")
r = {"trip_id": 1, "kind": "Tyre puncture", "delay": 10, "condition": "Needs repair"}
assert c.post("/api/incidents", json=r).status_code == 401
assert c.post("/api/incidents", json=r | {"trip_id": 2}, headers=d).status_code == 403
assert c.post("/api/incidents", json=r, headers=d).status_code == 200
assert c.get("/api/state").json()["trips"][0]["alerts"] == []
assert c.patch("/api/incidents/1", json={"status": "approved"}, headers=d).status_code == 403
assert c.patch("/api/incidents/1", json={"status": "approved"}, headers=a).status_code == 200
t = c.get("/api/state").json()["trips"][0]; assert t["status"] == "Delayed" and t["late"] == 10
assert c.patch("/api/incidents/1", json={"status": "resolved"}, headers=a).status_code == 200
assert c.get("/api/state").json()["trips"][0]["alerts"] == []
assert c.post("/api/buses", json={"number": "KA-TEST", "name": "T"}, headers=a).status_code == 200
assert c.post("/api/trips", json={"bus_id": 3, "route_id": 1}, headers=a).status_code == 200
with c.websocket_connect("/ws") as w: assert len(w.receive_json()["trips"]) == 3
print("ALL TESTS PASSED", c.get("/api/admin", headers=a).json()["metrics"])

assert c.post("/api/gps", json={"trip_id": 4, "lat": 12.32, "lng": 76.76}, headers=a).status_code == 404
tid = c.get("/api/state").json()["trips"][-1]["trip"]
assert c.post("/api/gps", json={"trip_id": tid, "lat": 12.324, "lng": 76.795}, headers=a).status_code == 200
assert c.post("/api/gps", json={"trip_id": tid, "lat": 13, "lng": 77.5}, headers=a).status_code == 422
assert c.post("/api/crowd", json={"trip_id": tid, "level": "Full"}, headers=a).status_code == 200
t = c.get("/api/state").json()["trips"][-1]; assert t["source"] == "phone GPS" and t["done"] == 18 and t["crowd"] == "Full"
assert c.delete("/api/buses/3", headers=a).status_code == 409
assert c.delete(f"/api/trips/{tid}", headers=a).status_code == 200
assert c.put("/api/buses/3", json={"number": "KA-NEW", "name": "N"}, headers=a).status_code == 200
assert c.delete("/api/buses/3", headers=a).status_code == 200
new = {"name": "R", "stops": [{"name": "A", "km": 0, "lat": 12, "lng": 76}, {"name": "B", "km": 5, "lat": 12.1, "lng": 76}]}
assert c.post("/api/routes", json=new, headers=a).status_code == 200
assert c.put("/api/routes/3", json=new, headers=a).status_code == 200
assert c.delete("/api/routes/3", headers=a).status_code == 200
print("NEW FEATURE TESTS PASSED")
import time, main
from sqlalchemy.orm import Session
plan = {"bus_id": 1, "route_id": 1, "dep": time.strftime("%H:%M"), "arr": time.strftime("%H:%M", time.localtime(time.time()+14400)), "days": "0123456", "bus_type": "Express"}
assert c.post("/api/schedules", json=plan).status_code == 401
assert c.post("/api/schedules", json=plan, headers=a).status_code == 200
assert c.put("/api/schedules/1", json=plan | {"platform": "Sample 2"}, headers=a).status_code == 200
assert c.get("/api/timetable").json()[0]["platform"] == "Sample 2"
assert c.get("/api/reports", headers=a).json()["total"]["trips"] == 0
assert c.post("/api/schedules/1/start", headers=a).status_code == 200
t = [x for x in c.get("/api/state").json()["trips"] if x["timing"]][0]; assert t["timing"]["status"] == "On time"
with Session(main.engine) as db:
    db.get(main.Trip, t["trip"]).started -= 3600; db.commit()
rep = c.get("/api/reports", headers=a).json()["total"]; assert rep["trips"] == 1 and rep["arr_on_time"] == 1
assert len(c.get("/api/admin", headers=a).json()["routes"]) == 4
print("TIMETABLE TESTS PASSED")
p = {"username": "rider1", "password": "Passw0rd1"}
assert c.post("/api/register", json=p | {"password": "short"}).status_code == 422
assert c.post("/api/register", json=p | {"role": "admin"}).status_code == 200
rider = h("rider1", "Passw0rd1")
assert c.get("/api/users", headers=rider).status_code == 403
assert all("password" not in k for u in c.get("/api/users", headers=a).json() for k in u)
with Session(main.engine) as db: assert db.get(main.User, 3).password_hash.startswith("$argon2id$")
assert c.patch("/api/users/3", json={"active": False}, headers=a).status_code == 200
assert c.post("/api/incidents", json=r, headers=rider).status_code == 401
assert c.post("/api/login", json=p).status_code == 401
assert c.post("/api/logout", headers=d).status_code == 200
assert c.post("/api/incidents", json=r, headers=d).status_code == 401
print("ACCOUNT AND MIGRATION TESTS PASSED")
a2 = h("admin", "Passw0rd1")
assert c.post("/api/password", json={"old": "bad", "new": "Newpass12"}, headers=a2).status_code == 400
assert c.post("/api/password", json={"old": "Passw0rd1", "new": "Newpass12"}, headers=a2).status_code == 200
assert c.get("/api/users", headers=a2).status_code == 401 and h("admin", "Newpass12")
print("PASSWORD TEST PASSED")
x = c.get("/api/state").json()["trips"]
sel = [t for t in x if t["route"].endswith("Mandya")][0]
alt = c.get(f"/api/alternatives/{sel['trip']}", params={"board": "Mysuru CBS"}); assert alt.status_code == 200
assert [v["arrive"] for v in alt.json()] == sorted(v["arrive"] for v in alt.json())
assert c.get(f"/api/alternatives/{sel['trip']}", params={"board": "Nowhere"}).status_code == 422
assert "recent" in c.get("/api/reports", headers={"Authorization": "Bearer " + c.post("/api/login", json={"username": "admin", "password": "Newpass12"}).json()["token"]}).json()
print("ALTERNATIVES TEST PASSED")
q = {"username": "admin", "password": "Newpass12"}
assert c.post("/api/login", json=q | {"portal": "driver"}).status_code == 401
assert c.post("/api/login", json=q | {"portal": "admin"}).status_code == 200
print("SEPARATE PORTAL LOGIN TEST PASSED")
a3, d2 = h("admin", "Newpass12"), h("driver1", "Passw0rd1")
assert c.get("/api/driver/me", headers=a3).status_code == 403
assert c.get("/api/driver/me", headers=d2).json()["buses"][0]["number"] == "KA-09-DEMO-01"
assert c.post("/api/driver/start", json={"bus_id": 2, "route_id": 1}, headers=d2).status_code == 403
assert c.post("/api/driver/start", json={"bus_id": 1, "route_id": 1}, headers=d2).status_code == 200
tid = [t for t in c.get("/api/state").json()["trips"] if t["number"] == "KA-09-DEMO-01"][0]["trip"]
assert c.post("/api/incidents", json={"trip_id": tid, "kind": "Road diversion", "delay": 5, "location": "Near Maddur"}, headers=d2).status_code == 200
assert c.get("/api/admin", headers=a3).json()["incidents"][0]["location"] == "Near Maddur"
assert c.get(f"/api/gps/{tid}/history", headers=a3).json() and c.get(f"/api/gps/{tid}/history", headers=d2).status_code == 403
assert c.get("/api/state").json()["trips"][0]["stoplog"][0]["stop"] == "Mysuru CBS"
assert c.post(f"/api/trips/{tid}/status", json={"status": "cancelled"}, headers=d2).status_code == 200
assert c.get("/api/admin", headers=a3).json()["counts"]["cancelled"] == 1
bus1 = {"number": "KA-09-DEMO-01", "name": "Bannur Express", "driver": "driver1", "operator": "Demo Operator"}
assert c.put("/api/buses/1", json=bus1 | {"status": "Inactive"}, headers=a3).status_code == 200
assert c.post("/api/driver/start", json={"bus_id": 1, "route_id": 1}, headers=d2).status_code == 409
assert c.put("/api/buses/1", json=bus1, headers=a3).status_code == 200
sid = c.get("/api/timetable").json()[0]["id"]
assert c.put(f"/api/schedules/{sid}", json=plan | {"bus_id": 2, "platform": "P9"}, headers=a3).status_code == 200
assert c.post(f"/api/schedules/{sid}/start", headers=d2).status_code == 403
assert c.post(f"/api/schedules/{sid}/start", headers=a3).status_code == 200
tm = [t for t in c.get("/api/state").json()["trips"] if t["number"] == "KA-09-DEMO-02"][0]["timing"]; assert "P9" not in tm["platform_note"] or "from" in tm["platform_note"]
assert c.delete(f"/api/schedules/{sid}", headers=a3).status_code == 200 and not c.get("/api/timetable").json()
seg = {"name": "Seg", "stops": [{"name": "A", "km": 0, "lat": 12, "lng": 76}, {"name": "B", "km": 10, "lat": 12.1, "lng": 76, "speed": 60, "dwell": 5}, {"name": "C", "km": 20, "lat": 12.2, "lng": 76, "speed": 30}]}
assert c.post("/api/routes", json=seg, headers=a3).status_code == 200
adm = c.get("/api/admin", headers=a3).json(); rid = [r for r in adm["routes"] if r["name"] == "Seg"][0]["id"]
assert c.post("/api/buses", json={"number": "KA-SEG-1", "name": "Seg"}, headers=a3).status_code == 200
bid = [b for b in c.get("/api/admin", headers=a3).json()["buses"] if b["number"] == "KA-SEG-1"][0]["id"]
assert c.post("/api/trips", json={"bus_id": bid, "route_id": rid}, headers=a3).status_code == 200
eta = [t for t in c.get("/api/state").json()["trips"] if t["number"] == "KA-SEG-1"][0]["eta"]
tl = main.timeline(seg["stops"], 40, time.time()); assert round(tl[1][0]/60) == 10 and round(tl[2][0]/60) == 35
assert all(e["min"] > 0 and "naive" in e for e in eta) and eta[0]["min"] < eta[1]["min"]
assert c.get("/api/admin", headers=a3).json()["system"]["database"] == "sqlite"
print("FULL FEATURE TESTS PASSED")
info = c.get("/api/ml/info").json(); best = [m for m in info["models"] if m["name"] == info["best"]][0]
assert best["mae"] < info["baselines"]["current_speed"]["mae"] < info["baselines"]["timetable_speed"]["mae"] and best["r2"] > 0.95
pr = c.get("/api/ml/predict", params={"route_id": 2, "hour": 8.5, "dow": 1, "weather": 0}).json()["stops"]
rush = c.get("/api/ml/predict", params={"route_id": 2, "hour": 8.5, "dow": 1}).json()["stops"][-1]["ml"]
calm = c.get("/api/ml/predict", params={"route_id": 2, "hour": 13, "dow": 1}).json()["stops"][-1]["ml"]
rain = c.get("/api/ml/predict", params={"route_id": 2, "hour": 13, "dow": 1, "weather": 2}).json()["stops"][-1]["ml"]
assert [s["ml"] for s in pr] == sorted(s["ml"] for s in pr) and rush > calm and rain > calm, (rush, calm, rain)
assert c.get("/api/ml/predict", params={"route_id": 99}).status_code == 404 and c.get("/api/ml/predict", params={"route_id": 1, "hour": 30}).status_code == 422
assert c.post("/api/ml/retrain", params={"rows": 3000}, headers=d2).status_code == 403
assert c.post("/api/ml/retrain", params={"rows": 3000}, headers=a3).json()["data"] == "synthetic"
assert "ml_min" in c.get("/api/timetable").json()[0] if c.get("/api/timetable").json() else True
live = c.get("/api/ml/live").json(); assert set(live) == {"stops", "ml_mae", "naive_mae", "recent"}
print("ML TESTS PASSED", best["name"], best["mae"])
