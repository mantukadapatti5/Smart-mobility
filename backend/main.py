import re, asyncio, base64, hashlib, hmac, json, math, os, random, time
from contextlib import asynccontextmanager
from argon2 import PasswordHasher
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Text, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from ml import engine as ai, world

load_dotenv()
SECRET = os.environ.get("SECRET_KEY", "").encode()
if len(SECRET) < 32: raise SystemExit("Set SECRET_KEY (32+ characters) in .env")
SCALE = float(os.getenv("TIME_SCALE") or 10)   # 1 real second = SCALE bus seconds
engine = create_engine(os.getenv("DATABASE_URL") or "sqlite:///bus.db", pool_pre_ping=True)

class Base(DeclarativeBase): pass
class Route(Base):
    __tablename__ = "st_routes"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    stops: Mapped[str] = mapped_column(Text)  # JSON [{name,km,lat,lng}]
class Bus(Base):
    __tablename__ = "st_buses"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    driver: Mapped[str] = mapped_column(String(40), default="")
    condition: Mapped[str] = mapped_column(String(30), default="Good")
    operator: Mapped[str] = mapped_column(String(60), default="KSRTC Demo", server_default="KSRTC Demo")
    status: Mapped[str] = mapped_column(String(10), default="Active", server_default="Active")
class Trip(Base):
    __tablename__ = "st_trips"
    id: Mapped[int] = mapped_column(primary_key=True)
    bus_id: Mapped[int]
    route_id: Mapped[int]
    speed: Mapped[float]
    started: Mapped[float]
    active: Mapped[bool] = mapped_column(default=True)
    cancelled: Mapped[bool] = mapped_column(default=False, server_default="0")
    ended: Mapped[float] = mapped_column(default=0, server_default="0")
class Incident(Base):
    __tablename__ = "st_incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int]
    kind: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(String(300), default="")
    delay: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created: Mapped[float]
    began: Mapped[float] = mapped_column(default=0)
    ended: Mapped[float] = mapped_column(default=0)
    location: Mapped[str] = mapped_column(String(120), default="", server_default="")

class Gps(Base):
    __tablename__ = "st_gps"
    trip_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    lat: Mapped[float]
    lng: Mapped[float]
    km: Mapped[float]
    at: Mapped[float]
class Crowd(Base):
    __tablename__ = "st_crowd"
    trip_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    level: Mapped[str] = mapped_column(String(10))
    at: Mapped[float]

def project(stops, lat, lng):
    """Nearest point on the route: (distance off route in km, km from start)"""
    best = None
    for a, b in zip(stops, stops[1:]):
        xy = lambda la, lo: ((lo-a["lng"])*111.3*math.cos(math.radians(a["lat"])), (la-a["lat"])*111.3)
        (bx, by), (px, py) = xy(b["lat"], b["lng"]), xy(lat, lng)
        f = max(0, min(1, (px*bx+py*by)/((bx*bx+by*by) or 1)))
        c = (math.hypot(px-f*bx, py-f*by), a["km"]+f*(b["km"]-a["km"]))
        best = min(best or c, c)
    return best

class Schedule(Base):
    __tablename__ = "st_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    bus_id: Mapped[int]
    route_id: Mapped[int]
    dep: Mapped[str] = mapped_column(String(5))
    arr: Mapped[str] = mapped_column(String(5))
    days: Mapped[str] = mapped_column(String(7))  # 0=Monday
    bus_type: Mapped[str] = mapped_column(String(30))
    platform: Mapped[str] = mapped_column(String(30))
    boarding: Mapped[str] = mapped_column(String(100))
    stop_times: Mapped[str] = mapped_column(String(300), default="")
    active: Mapped[bool] = mapped_column(default=True)
    platform_prev: Mapped[str] = mapped_column(String(30), default="", server_default="")
    platform_changed: Mapped[float] = mapped_column(default=0, server_default="0")
class GpsLog(Base):
    __tablename__ = "st_gpslog"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(index=True)
    lat: Mapped[float]
    lng: Mapped[float]
    at: Mapped[float]
    source: Mapped[str] = mapped_column(String(12))
class StopLog(Base):
    __tablename__ = "st_stoplog"
    trip_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    stop: Mapped[str] = mapped_column(String(120), primary_key=True)
    actual: Mapped[float]
class PredLog(Base):
    __tablename__ = "st_predlog"
    trip_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    stop: Mapped[str] = mapped_column(String(120), primary_key=True)
    ml_at: Mapped[float]
    naive_at: Mapped[float]
class Run(Base):
    __tablename__ = "st_runs"
    trip_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    schedule_id: Mapped[int]
    bus: Mapped[str] = mapped_column(String(30))
    route: Mapped[str] = mapped_column(String(120))
    sched_dep: Mapped[float]
    sched_arr: Mapped[float]
    actual_dep: Mapped[float]
    actual_arr: Mapped[float] = mapped_column(default=0)

class User(Base):
    __tablename__ = "st_users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10))
    active: Mapped[bool] = mapped_column(default=True)
    version: Mapped[int] = mapped_column(default=0)  # raising it logs the user out

def seed():
    with Session(engine) as db:
        if not db.scalar(select(Route)):
            # Coordinates and intermediate points are APPROXIMATE demo values
            def stops(*s): return json.dumps([dict(zip(("name","km","lat","lng"), x)) for x in s])
            db.add_all([
              Route(name="Mysuru CBS - Bannur", stops=stops(("Mysuru CBS",0,12.3089,76.6535),("Demo Point A",8,12.314,76.720),("Demo Point B",18,12.324,76.795),("Bannur",28,12.333,76.863))),
              Route(name="Mysuru CBS - Mandya", stops=stops(("Mysuru CBS",0,12.3089,76.6535),("Srirangapatna",16,12.4181,76.6947),("Mandya",45,12.5223,76.8975))),
              Bus(number="KA-09-DEMO-01", name="Bannur Express", driver="driver1"),
              Bus(number="KA-09-DEMO-02", name="Mandya Ordinary", driver="driver2")])
            db.commit()
            db.add_all([Trip(bus_id=1, route_id=1, speed=40, started=time.time()),
                        Trip(bus_id=2, route_id=2, speed=45, started=time.time())])
            db.commit()

    with Session(engine) as db:
        far = [("Mysuru CBS",0,12.3089,76.6535),("Mandya",45,12.5223,76.8975),("Maddur",62,12.5843,77.045),("Channapatna",88,12.6518,77.2067),("Ramanagara",101,12.7209,77.281)]
        for name, last in [("Mysuru - Bengaluru KSRTC Bus Station", ("Bengaluru KSRTC Bus Station",150,12.9776,77.5714)),
                           ("Mysuru - Manipal Hospital Bengaluru", ("Manipal Hospital",158,12.9592,77.6494))]:
            if not db.scalar(select(Route).where(Route.name == name)):
                db.add(Route(name=name, stops=json.dumps([dict(zip(("name","km","lat","lng"), x)) for x in far+[last]])))
        db.commit()

ai.load()

hasher = PasswordHasher()  # Argon2id
FAILS: dict[str, list[float]] = {}
def sign(body): return hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
def token(u):
    body = base64.urlsafe_b64encode(f"{u.id}|{u.version}|{int(time.time())+28800}".encode()).decode()
    return body + "." + sign(body)
def auth(header, *roles):
    try:
        body, sig = header.removeprefix("Bearer ").split(".")
        assert hmac.compare_digest(sig, sign(body))
        uid, ver, exp = map(int, base64.urlsafe_b64decode(body).decode().split("|"))
        with Session(engine) as db: u = db.get(User, uid)
        assert exp > time.time() and u and u.active and u.version == ver
    except Exception:
        raise HTTPException(401, "Please log in again")
    if roles and u.role not in roles: raise HTTPException(403, "Not allowed")
    return u.username, u.role
def add_user(db, username, password, role):
    name = username.strip().lower()
    if not (3 <= len(name) <= 40 and name.isalnum()): raise HTTPException(422, "Username: 3-40 letters or digits")
    if not (8 <= len(password) <= 128 and any(c.isdigit() for c in password) and any(c.isalpha() for c in password)):
        raise HTTPException(422, "Password: 8+ characters with a letter and a digit")
    if db.scalar(select(User).where(User.username == name)): raise HTTPException(409, "Username taken")
    db.add(User(username=name, password_hash=hasher.hash(password), role=role)); db.commit()

START, WS, LAST_LOG = time.time(), [0], {}
def timeline(stops, v, start):
    """(arrival, departure) in bus-seconds for each stop, using per-segment speed and stop dwell time"""
    t, out = 0, []
    for i, s in enumerate(stops):
        if i:
            a, b, lt = stops[i-1]["km"], s["km"], time.localtime(start + t)
            c = world.city_len(a, b, stops[-1]["km"])
            t += (c/world.CITY + (b - a - c))/((s.get("speed") or v)*world.traffic(lt.tm_hour + lt.tm_min/60, lt.tm_wday))*3600
        arr = t
        if 0 < i < len(stops)-1: t += (s.get("dwell") or 0)*60
        out.append((arr, t))
    return out
def where(stops, tl, T):
    for i in range(1, len(stops)):
        if T <= tl[i][0]:
            if T <= tl[i-1][1]: return stops[i-1]["km"]
            return stops[i-1]["km"] + (stops[i]["km"] - stops[i-1]["km"])*(T - tl[i-1][1])/(tl[i][0] - tl[i-1][1])
    return stops[-1]["km"]
def parse_times(text):
    out = {}
    for part in text.split(","):
        name, _, hm = part.strip().rpartition(" ")
        if name and re.fullmatch(r"\d\d:\d\d", hm): out[name] = hm
    return out

def pass_time(target, started, holds):
    """Bus-clock time when the bus had driven `target` seconds, counting stops for approved delays."""
    r = started + target/SCALE
    for began, length in sorted(holds):
        if began < r: r += length
    return started + (r - started)*SCALE
def predict_route(stops, hour, dow, weather=0, nominal=40):
    L, rows = stops[-1]["km"], []
    for j in range(1, len(stops)):
        mid = stops[1:j]; cur = nominal*(world.CITY if world.city_len(0, .1, L) > .05 else 1)*world.traffic(hour, dow)*world.WEATHER[weather]
        rows.append([stops[j]["km"], world.city_len(0, stops[j]["km"], L), len(mid), sum(x.get("dwell") or 0 for x in mid), hour, dow, weather, nominal, cur])
    return [{"name": stops[j+1]["name"], "km": stops[j+1]["km"], "ml": round(float(m), 1), "naive": round(r[0]/nominal*60 + r[3], 1)} for j, (m, r) in enumerate(zip(ai.predict(rows), rows))]
def journey_min(stops_json, dep):
    return round(predict_route(json.loads(stops_json), int(dep[:2]) + int(dep[3:])/60, time.localtime().tm_wday)[-1]["ml"])

def state(admin=False):
    now, out = time.time(), []
    with Session(engine) as db:
        incidents = db.scalars(select(Incident).order_by(Incident.id.desc())).all()
        for t in db.scalars(select(Trip).where(Trip.active)):
            bus, route = db.get(Bus, t.bus_id), db.get(Route, t.route_id)
            stops, total_held, hold_left, alerts, holds = json.loads(route.stops), 0, 0, [], []
            for i in incidents:
                if i.trip_id != t.id or i.status not in ("approved", "resolved"): continue
                end = i.began + i.delay*60/SCALE
                if i.ended: end = min(end, i.ended)
                h = max(0, min(now, end) - i.began); total_held += h; holds.append((i.began, h))
                if i.status == "approved":
                    left = max(0, end - now)*SCALE/60
                    hold_left += left
                    alerts.append({"kind": i.kind, "note": i.note, "location": i.location, "delay": i.delay, "left": round(left)})
            length = stops[-1]["km"]
            tl = timeline(stops, t.speed, t.started); T = max(0, now - t.started - total_held)*SCALE
            km = where(stops, tl, T)
            a, b = next(((a, b) for a, b in zip(stops, stops[1:]) if km <= b["km"]), stops[-2:])
            f = (km - a["km"])/((b["km"] - a["km"]) or 1)
            lat, lng = a["lat"]+(b["lat"]-a["lat"])*f, a["lng"]+(b["lng"]-a["lng"])*f
            gps, crowd = db.get(Gps, t.id), db.get(Crowd, t.id)
            live_fix = gps is not None and now - gps.at < 30
            if live_fix: lat, lng, km = gps.lat, gps.lng, gps.km
            ahead = [s for s in stops if s["km"] > km]
            bus_now = t.started + (now - t.started)*SCALE
            lt = time.localtime(bus_now); hour = lt.tm_hour + lt.tm_min/60
            nominal = (ahead[0].get("speed") if ahead else None) or t.speed
            cur_v = nominal*(world.CITY if world.city_len(km, km + .1, length) > .05 else 1)*world.traffic(hour, lt.tm_wday)
            rows = [[s["km"]-km, world.city_len(km, s["km"], length), sum(1 for x in stops if km < x["km"] < s["km"]),
                     sum(x.get("dwell") or 0 for x in stops if km < x["km"] < s["km"]), hour, lt.tm_wday, 0, nominal, cur_v] for s in ahead]
            mins = list(ai.predict(rows)) if rows else []
            naive = [r[0]/nominal*60 + r[3] for r in rows]
            eta = [{"name": s["name"], "km": round(s["km"]-km, 1), "min": math.ceil(m + hold_left), "naive": math.ceil(n + hold_left)} for s, m, n in zip(ahead, mins, naive)]
            pseen = {r.stop for r in db.scalars(select(PredLog).where(PredLog.trip_id == t.id))}
            for s, m, n in zip(ahead, mins, naive):
                if s["name"] not in pseen: db.merge(PredLog(trip_id=t.id, stop=s["name"], ml_at=bus_now + m*60, naive_at=bus_now + n*60))
            if now - LAST_LOG.get(t.id, 0) >= 10:
                LAST_LOG[t.id] = now; db.add(GpsLog(trip_id=t.id, lat=lat, lng=lng, at=now, source="phone" if live_fix else "simulated"))
            seen = {r.stop: r.actual for r in db.scalars(select(StopLog).where(StopLog.trip_id == t.id))}
            for idx, s in enumerate(stops):
                if s["km"] <= km + 1e-6 and s["name"] not in seen:
                    seen[s["name"]] = t.started if s["km"] == 0 else bus_now if live_fix else pass_time(tl[idx][0], t.started, holds)
                    db.merge(StopLog(trip_id=t.id, stop=s["name"], actual=seen[s["name"]]))
            run, sch, timing = db.get(Run, t.id), None, None
            if run:
                sch = db.get(Schedule, run.schedule_id)
                if not ahead and not run.actual_arr:
                    run.actual_arr = now if live_fix else pass_time(tl[-1][0], t.started, holds)
                expected = run.actual_arr or t.started + (now-t.started)*SCALE + eta[-1]["min"]*60
                delay = round((expected - run.sched_arr)/60)
                timing = {"sched_dep": run.sched_dep, "actual_dep": run.actual_dep, "sched_arr": run.sched_arr, "expected": expected,
                          "delay": delay, "status": "Completed" if not ahead else "Delayed" if delay > 5 else "On time"}
                if sch: timing |= {"bus_type": sch.bus_type, "platform": sch.platform, "boarding": sch.boarding,
                                     "platform_note": f"Platform changed from {sch.platform_prev} to {sch.platform}" if sch.platform_changed and now - sch.platform_changed < 21600 else ""}
            sched = parse_times(sch.stop_times) if sch else {}
            slog = [{"stop": s["name"], "actual": seen[s["name"]], "sched": sched.get(s["name"], "")} for s in stops if s["name"] in seen]
            out.append({"timing": timing, "stoplog": slog, "operator": bus.operator, "trip": t.id, "number": bus.number, "bus": bus.name, "driver": bus.driver, "condition": bus.condition,
                "route": route.name, "stops": stops, "lat": lat, "lng": lng, "source": "phone GPS" if live_fix else "simulated", "updated": gps.at if live_fix else now,
                "gps_note": "Phone GPS lost, showing simulated position" if gps and not live_fix and ahead else "", "crowd": crowd.level if crowd and now - crowd.at < 1800 else None,
                "done": round(km, 1), "left": round(length-km, 1), "started": t.started, "eta": eta, "alerts": alerts,
                "late": round(total_held*SCALE/60 + hold_left),
                "status": "Arrived" if not ahead else "Delayed" if hold_left else "Running",
                "model": ai.name(), "ml": eta[-1]["min"] if ahead else 0})
        try: db.commit()
        except Exception: db.rollback()
        data = {"trips": out}
        if admin:
            finished = db.scalars(select(Trip).where(Trip.active == False)).all()  # noqa: E712
            row = lambda o: {c.name: getattr(o, c.name) for c in o.__table__.columns}
            data |= {"buses": [row(x) for x in db.scalars(select(Bus))], "routes": [row(x) for x in db.scalars(select(Route))],
                     "incidents": [row(x) for x in incidents[:30]], "drivers": list(db.scalars(select(User.username).where(User.role == "driver", User.active))), "metrics": ai.summary(),
                     "counts": {"completed": sum(not x.cancelled for x in finished), "cancelled": sum(x.cancelled for x in finished)},
                     "system": {"uptime_min": round((now - START)/60), "ws_clients": WS[0], "database": engine.dialect.name, "time_scale": SCALE,
                                "gps_rows": len(db.scalars(select(GpsLog.id)).all()), "users": len(db.scalars(select(User.id)).all())}}
    return data

@asynccontextmanager
async def lifespan(_):
    seed(); yield
app = FastAPI(title="Smart Live Bus Tracking (simulated data)", lifespan=lifespan)
class Login(BaseModel): username: str; password: str; portal: str | None = None
class Report(BaseModel):
    trip_id: int; kind: str = Field(max_length=40); note: str = Field("", max_length=300)
    delay: int = Field(ge=1, le=240); condition: str = Field("Good", max_length=30); location: str = Field("", max_length=120)
class Decision(BaseModel): status: str; delay: int | None = Field(None, ge=1, le=240)
class NewBus(BaseModel):
    number: str = Field(min_length=3); name: str; driver: str = ""; operator: str = Field("KSRTC Demo", max_length=60); status: str = Field("Active", pattern="^(Active|Inactive)$")
class Stop(BaseModel): speed: float | None = Field(None, gt=0, le=120); dwell: float = Field(0, ge=0, le=60); name: str; km: float = Field(ge=0); lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)
class NewRoute(BaseModel): name: str; stops: list[Stop] = Field(min_length=2)
class Start(BaseModel): bus_id: int; route_id: int; speed: float = Field(40, gt=0, le=100)

@app.post("/api/register")
def register(d: Login):
    with Session(engine) as db: add_user(db, d.username, d.password, "passenger")
    return {"ok": True}
@app.post("/api/login")
def login(d: Login):
    name, now = d.username.strip().lower()[:40], time.time()
    FAILS[name] = [t for t in FAILS.get(name, []) if now - t < 300]
    if len(FAILS[name]) >= 5: raise HTTPException(429, "Too many attempts. Wait 5 minutes.")
    with Session(engine) as db:
        u = db.scalar(select(User).where(User.username == name))
        try:
            assert u and u.active and (d.portal is None or u.role == d.portal)
            hasher.verify(u.password_hash, d.password)
        except Exception:
            FAILS[name].append(now); raise HTTPException(401, "Wrong username or password")
        return {"token": token(u), "user": u.username, "role": u.role}
@app.post("/api/logout")
def logout(authorization: str = Header("")):
    name, _ = auth(authorization)
    with Session(engine) as db:
        db.scalar(select(User).where(User.username == name)).version += 1; db.commit()
    return {"ok": True}
class Password(BaseModel): old: str; new: str = Field(min_length=8, max_length=128)
@app.post("/api/password")
def change_password(d: Password, authorization: str = Header("")):
    name, _ = auth(authorization)
    if not (any(c.isdigit() for c in d.new) and any(c.isalpha() for c in d.new)): raise HTTPException(422, "Use a letter and a digit")
    with Session(engine) as db:
        u = db.scalar(select(User).where(User.username == name))
        try: hasher.verify(u.password_hash, d.old)
        except Exception: raise HTTPException(400, "Current password is wrong")
        u.password_hash, u.version = hasher.hash(d.new), u.version + 1; db.commit()
    return {"ok": True}
class NewUser(Login): role: str = Field(pattern="^(admin|driver|passenger)$")
class Active(BaseModel): active: bool
@app.get("/api/users")
def users(authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        return [{"id": u.id, "username": u.username, "role": u.role, "active": u.active} for u in db.scalars(select(User))]
@app.post("/api/users")
def create_user(d: NewUser, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db: add_user(db, d.username, d.password, d.role)
    return {"ok": True}
@app.patch("/api/users/{uid}")
def set_active(uid: int, d: Active, authorization: str = Header("")):
    me, _ = auth(authorization, "admin")
    with Session(engine) as db:
        u = db.get(User, uid)
        if not u or u.username == me: raise HTTPException(400, "You cannot change this account")
        u.active = d.active; u.version += 1; db.commit()
    return {"ok": True}
@app.get("/api/state")
def public(): return state()
@app.get("/api/admin")
def admin_state(authorization: str = Header("")):
    auth(authorization, "admin"); return state(True)
@app.post("/api/incidents")
def report(d: Report, authorization: str = Header("")):
    user, role = auth(authorization, "admin", "driver")
    with Session(engine) as db:
        t = db.get(Trip, d.trip_id)
        if not t or not t.active: raise HTTPException(404, "No active trip")
        bus = db.get(Bus, t.bus_id)
        if role == "driver" and bus.driver != user: raise HTTPException(403, "Not your bus")
        bus.condition = d.condition
        db.add(Incident(trip_id=t.id, kind=d.kind, note=d.note, delay=d.delay, location=d.location, created=time.time()))
        db.commit()
    return {"ok": True}
@app.patch("/api/incidents/{iid}")
def decide(iid: int, d: Decision, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        i = db.get(Incident, iid)
        if not i or (i.status, d.status) not in [("pending","approved"), ("pending","rejected"), ("approved","resolved")]:
            raise HTTPException(400, "Invalid change")
        if d.status == "approved":
            for old in db.scalars(select(Incident).where(Incident.trip_id == i.trip_id, Incident.status == "approved")):
                old.status, old.ended = "resolved", time.time()
            i.began, i.delay = time.time(), d.delay or i.delay
        if d.status == "resolved":
            i.ended = time.time(); db.get(Bus, db.get(Trip, i.trip_id).bus_id).condition = "Good"
        i.status = d.status
        db.commit()
    return {"ok": True}
@app.post("/api/buses")
def add_bus(d: NewBus, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        if db.scalar(select(Bus).where(Bus.number == d.number)): raise HTTPException(409, "Bus number exists")
        db.add(Bus(**d.model_dump())); db.commit()
    return {"ok": True}
@app.post("/api/routes")
def add_route(d: NewRoute, authorization: str = Header("")):
    auth(authorization, "admin")
    kms = [s.km for s in d.stops]
    if kms[0] != 0 or any(b <= a for a, b in zip(kms, kms[1:])): raise HTTPException(422, "Distances must start at 0 and increase")
    with Session(engine) as db:
        db.add(Route(name=d.name, stops=json.dumps([s.model_dump() for s in d.stops]))); db.commit()
    return {"ok": True}
@app.post("/api/trips")
def start(d: Start, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db: begin_trip(db, d.bus_id, d.route_id, d.speed)
    return {"ok": True}
def begin_trip(db, bus_id, route_id, speed):
    bus = db.get(Bus, bus_id)
    if not bus or not db.get(Route, route_id): raise HTTPException(404, "Unknown bus or route")
    if bus.status != "Active": raise HTTPException(409, "Bus is inactive")
    for t in db.scalars(select(Trip).where(Trip.bus_id == bus_id, Trip.active)): end_trip(db, t)
    db.add(Trip(bus_id=bus_id, route_id=route_id, speed=speed, started=time.time())); db.commit()
@app.get("/api/driver/me")
def driver_me(authorization: str = Header("")):
    user, _ = auth(authorization, "driver")
    with Session(engine) as db:
        buses = db.scalars(select(Bus).where(Bus.driver == user)).all(); ids = {b.id for b in buses}
        return {"buses": [as_dict(b) for b in buses], "routes": [{"id": r.id, "name": r.name, "stops": json.loads(r.stops)} for r in db.scalars(select(Route))],
                "schedules": [x for x in timetable() if x["bus_id"] in ids and x["active"]]}
@app.post("/api/driver/start")
def driver_start(d: Start, authorization: str = Header("")):
    user, _ = auth(authorization, "driver")
    with Session(engine) as db:
        bus = db.get(Bus, d.bus_id)
        if not bus or bus.driver != user: raise HTTPException(403, "Not your bus")
        begin_trip(db, d.bus_id, d.route_id, d.speed)
    return {"ok": True}
class TripStatus(BaseModel): status: str = Field(pattern="^(completed|cancelled)$")
@app.post("/api/trips/{tid}/status")
def trip_status(tid: int, d: TripStatus, authorization: str = Header("")):
    with Session(engine) as db:
        t = own_trip(db, tid, authorization)
        end_trip(db, t, d.status == "cancelled"); db.commit()
    return {"ok": True}
@app.get("/api/gps/{tid}/history")
def gps_history(tid: int, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        return [as_dict(x) for x in db.scalars(select(GpsLog).where(GpsLog.trip_id == tid).order_by(GpsLog.id.desc()).limit(30))]
class Fix(BaseModel): trip_id: int; lat: float = Field(ge=-90, le=90); lng: float = Field(ge=-180, le=180)
class Level(BaseModel): trip_id: int; level: str = Field(pattern="^(Low|Medium|Full)$")

def own_trip(db, tid, header):
    user, role = auth(header, "admin", "driver")
    t = db.get(Trip, tid)
    if not t or not t.active: raise HTTPException(404, "No active trip")
    if role == "driver" and db.get(Bus, t.bus_id).driver != user: raise HTTPException(403, "Not your bus")
    return t
@app.post("/api/gps")
def gps_fix(d: Fix, authorization: str = Header("")):
    with Session(engine) as db:
        t = own_trip(db, d.trip_id, authorization)
        off, km = project(json.loads(db.get(Route, t.route_id).stops), d.lat, d.lng)
        if off > 3: raise HTTPException(422, f"You are {off:.1f} km from this route, so the location was not used")
        db.merge(Gps(**d.model_dump(), km=km, at=time.time())); db.commit()
    return {"ok": True}
@app.post("/api/crowd")
def set_crowd(d: Level, authorization: str = Header("")):
    with Session(engine) as db:
        own_trip(db, d.trip_id, authorization)
        db.merge(Crowd(**d.model_dump(), at=time.time())); db.commit()
    return {"ok": True}

def end_trip(db, t, cancelled=False):
    t.active, t.cancelled, t.ended = False, cancelled, time.time()
    for i in db.scalars(select(Incident).where(Incident.trip_id == t.id)):
        if i.status == "pending": i.status = "rejected"
        elif i.status == "approved": i.status, i.ended = "resolved", time.time()
    db.get(Bus, t.bus_id).condition = "Good"
def busy(db, column, value):
    if db.scalar(select(Trip).where(column == value, Trip.active)): raise HTTPException(409, "End the active trip first")
@app.delete("/api/trips/{tid}")
def stop_trip(tid: int, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        t = db.get(Trip, tid)
        if not t or not t.active: raise HTTPException(404, "No active trip")
        end_trip(db, t); db.commit()
    return {"ok": True}
@app.put("/api/buses/{bid}")
def edit_bus(bid: int, d: NewBus, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        bus = db.get(Bus, bid)
        if not bus: raise HTTPException(404, "Unknown bus")
        if db.scalar(select(Bus).where(Bus.number == d.number, Bus.id != bid)): raise HTTPException(409, "Bus number exists")
        bus.number, bus.name, bus.driver, bus.operator, bus.status = d.number, d.name, d.driver, d.operator, d.status; db.commit()
    return {"ok": True}
@app.put("/api/routes/{rid}")
def edit_route(rid: int, d: NewRoute, authorization: str = Header("")):
    auth(authorization, "admin")
    kms = [s.km for s in d.stops]
    if kms[0] != 0 or any(b <= a for a, b in zip(kms, kms[1:])): raise HTTPException(422, "Distances must start at 0 and increase")
    with Session(engine) as db:
        route = db.get(Route, rid)
        if not route: raise HTTPException(404, "Unknown route")
        busy(db, Trip.route_id, rid)
        route.name, route.stops = d.name, json.dumps([s.model_dump() for s in d.stops]); db.commit()
    return {"ok": True}
@app.delete("/api/buses/{bid}")
def delete_bus(bid: int, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        bus = db.get(Bus, bid)
        if not bus: raise HTTPException(404, "Unknown bus")
        busy(db, Trip.bus_id, bid); db.delete(bus); db.commit()
    return {"ok": True}
@app.delete("/api/routes/{rid}")
def delete_route(rid: int, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        route = db.get(Route, rid)
        if not route: raise HTTPException(404, "Unknown route")
        busy(db, Trip.route_id, rid); db.delete(route); db.commit()
    return {"ok": True}
class Plan(BaseModel):
    bus_id: int; route_id: int
    dep: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$"); arr: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    days: str = Field(pattern="^[0-6]{1,7}$"); bus_type: str; platform: str = "Not set"; boarding: str = "Not set"
    stop_times: str = Field("", max_length=300); active: bool = True
def as_dict(o): return {c.name: getattr(o, c.name) for c in o.__table__.columns}

@app.get("/api/timetable")
def timetable():
    with Session(engine) as db:
        return [as_dict(s) | {"bus": b.number, "route": r.name, "ml_min": journey_min(r.stops, s.dep)} for s in db.scalars(select(Schedule).order_by(Schedule.dep))
                if (b := db.get(Bus, s.bus_id)) and (r := db.get(Route, s.route_id))]
@app.post("/api/schedules")
@app.put("/api/schedules/{sid}")
def save_schedule(d: Plan, sid: int | None = None, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        if not db.get(Bus, d.bus_id) or not db.get(Route, d.route_id): raise HTTPException(404, "Unknown bus or route")
        old = db.get(Schedule, sid) if sid else None
        if sid and not old: raise HTTPException(404, "Unknown schedule")
        keep = {"platform_prev": "", "platform_changed": 0}
        if old: keep = {"platform_prev": old.platform_prev, "platform_changed": old.platform_changed}
        if old and old.platform != d.platform: keep = {"platform_prev": old.platform, "platform_changed": time.time()}
        db.merge(Schedule(id=sid, **d.model_dump(), **keep)); db.commit()
    return {"ok": True}
@app.delete("/api/schedules/{sid}")
def delete_schedule(sid: int, authorization: str = Header("")):
    auth(authorization, "admin")
    with Session(engine) as db:
        s = db.get(Schedule, sid)
        if not s: raise HTTPException(404, "Unknown schedule")
        db.delete(s); db.commit()
    return {"ok": True}
@app.post("/api/schedules/{sid}/start")
def run_schedule(sid: int, speed: float = 40, authorization: str = Header("")):
    user, role = auth(authorization, "admin", "driver")
    now = time.time(); today = time.localtime(now)
    with Session(engine) as db:
        s = db.get(Schedule, sid)
        if not s or not s.active or str(today.tm_wday) not in s.days: raise HTTPException(409, "Schedule is inactive or not for today")
        bus, route = db.get(Bus, s.bus_id), db.get(Route, s.route_id)
        if not bus or not route: raise HTTPException(404, "Bus or route was deleted")
        if role == "driver" and bus.driver != user: raise HTTPException(403, "Not your bus")
        if bus.status != "Active": raise HTTPException(409, "Bus is inactive")
        if not 0 < speed <= 100: raise HTTPException(422, "Speed must be 1 to 100")
        at = lambda hm: time.mktime((*today[:3], int(hm[:2]), int(hm[3:]), 0, 0, 0, -1))
        dep, arr = at(s.dep), at(s.arr)
        if arr <= dep: arr += 86400
        for old in db.scalars(select(Trip).where(Trip.bus_id == s.bus_id, Trip.active)): end_trip(db, old)
        t = Trip(bus_id=s.bus_id, route_id=s.route_id, speed=speed, started=now); db.add(t); db.flush()
        db.merge(Run(trip_id=t.id, schedule_id=s.id, bus=bus.number, route=route.name, sched_dep=dep, sched_arr=arr, actual_dep=now, actual_arr=0)); db.commit()
    return {"ok": True}
@app.get("/api/reports")
def reports(days: int = 30, authorization: str = Header("")):
    auth(authorization, "admin")
    state()  # records any arrivals not yet saved
    with Session(engine) as db:
        runs = db.scalars(select(Run).where(Run.actual_arr > 0, Run.sched_dep > time.time() - days*86400).order_by(Run.sched_dep)).all()
    def summary(rows):
        n = len(rows)
        dep = [max(0, r.actual_dep - r.sched_dep)/60 for r in rows]; arr = [max(0, r.actual_arr - r.sched_arr)/60 for r in rows]
        return {"trips": n, "dep_on_time": sum(x <= 5 for x in dep), "dep_late": sum(x > 5 for x in dep),
                "arr_on_time": sum(x <= 5 for x in arr), "arr_late": sum(x > 5 for x in arr),
                "avg_delay": round(sum(arr)/n, 1) if n else 0, "punctuality": round(100*sum(x <= 5 for x in arr)/n) if n else 0,
                "avg_journey": round(sum(r.actual_arr - r.actual_dep for r in rows)/60/n) if n else 0}
    def group(key):
        keys = dict.fromkeys(key(r) for r in runs)
        return [{"name": k} | summary([r for r in runs if key(r) == k]) for k in keys]
    def clock(ts, day): return round((ts - time.mktime((*time.localtime(day)[:3], 0, 0, 0, 0, 0, -1)))/60)
    recent = [{"name": f"{r.bus} {time.strftime('%d/%m %H:%M', time.localtime(r.sched_dep))}"} | {k: clock(getattr(r, k), r.sched_dep) for k in ("sched_dep", "actual_dep", "sched_arr", "actual_arr")} for r in runs[-10:]]
    return {"recent": recent, "total": summary(runs), "bus": group(lambda r: r.bus), "route": group(lambda r: r.route),
            "day": group(lambda r: time.strftime("%d %b", time.localtime(r.sched_dep)))}
@app.get("/api/alternatives/{tid}")
def alternatives(tid: int, board: str):
    """Rules: reaches the same destination from the boarding stop, available; earliest arrival first"""
    trips = state()["trips"]
    sel = next((t for t in trips if t["trip"] == tid), None)
    if not sel: raise HTTPException(404, "No active trip")
    names = [s["name"] for s in sel["stops"]]; dest, out = names[-1], []
    if board not in names[:-1]: raise HTTPException(422, "Unknown boarding stop")
    for t in trips:
        eta = {e["name"]: e["min"] for e in t["eta"]}
        if t["trip"] == tid or t["condition"] == "Out of service" or board not in eta or dest not in eta or eta[board] >= eta[dest]: continue
        out.append({"number": t["number"], "route": t["route"], "type": (t["timing"] or {}).get("bus_type", "Not set"), "status": "On the road",
                    "wait": eta[board], "arrive": eta[dest], "delay": t["late"], "shared": len({s["name"] for s in t["stops"]} & set(names))})
    now = time.time(); today = time.localtime(now)
    with Session(engine) as db:
        for s in db.scalars(select(Schedule).where(Schedule.active)):
            bus, route = db.get(Bus, s.bus_id), db.get(Route, s.route_id)
            if not bus or not route or bus.condition == "Out of service" or bus.status != "Active" or str(today.tm_wday) not in s.days: continue
            stops = json.loads(route.stops); n = [x["name"] for x in stops]
            dep, arr = (time.mktime((*today[:3], int(v[:2]), int(v[3:]), 0, 0, 0, -1)) for v in (s.dep, s.arr))
            if dep <= now or n[0] != board or dest not in n: continue
            if arr <= dep: arr += 86400
            wait = round((dep-now)/60)
            out.append({"number": bus.number, "route": route.name, "type": s.bus_type, "status": "Departs " + s.dep, "wait": wait,
                        "arrive": round((arr-now)/60 if n[-1] == dest else wait + stops[n.index(dest)]["km"]/40*60), "delay": 0, "shared": len(set(n) & set(names))})
    res = sorted(out, key=lambda x: x["arrive"])
    mine = {e["name"]: e["min"] for e in sel["eta"]}.get(dest)
    for i, x in enumerate(res):
        diff = None if mine is None else mine - x["arrive"]
        x["why"] = ("Earliest expected arrival. " if i == 0 else "") + (f"Arrives {abs(diff)} min {'sooner' if diff > 0 else 'later'} than this bus." if diff else "Arrives at a similar time to this bus.")
    return res
@app.get("/api/routes")
def routes_public():
    with Session(engine) as db: return [{"id": r.id, "name": r.name, "stops": json.loads(r.stops)} for r in db.scalars(select(Route))]
@app.get("/api/ml/info")
def ml_info(): return ai.META
@app.get("/api/ml/predict")
def ml_predict(route_id: int, hour: float = Query(8, ge=0, lt=24), dow: int = Query(0, ge=0, le=6), weather: int = Query(0, ge=0, le=2), speed: float = Query(40, ge=10, le=100)):
    with Session(engine) as db:
        r = db.get(Route, route_id)
        if not r: raise HTTPException(404, "Unknown route")
        return {"route": r.name, "stops": predict_route(json.loads(r.stops), hour, dow, weather, speed)}
@app.get("/api/ml/live")
def ml_live():
    """Compares each stop's first prediction with the time the bus really passed it."""
    with Session(engine) as db:
        logs = {(x.trip_id, x.stop): x.actual for x in db.scalars(select(StopLog))}
        rows = [(p, logs[(p.trip_id, p.stop)]) for p in db.scalars(select(PredLog)) if (p.trip_id, p.stop) in logs]
    n = len(rows); mae = lambda f: round(sum(abs(a - f(p))/60 for p, a in rows)/n, 2) if n else None
    return {"stops": n, "ml_mae": mae(lambda p: p.ml_at), "naive_mae": mae(lambda p: p.naive_at),
            "recent": [{"trip": p.trip_id, "stop": p.stop, "ml_error": round((a - p.ml_at)/60, 1), "naive_error": round((a - p.naive_at)/60, 1)} for p, a in rows[-8:]]}
@app.post("/api/ml/retrain")
async def ml_retrain(rows: int = Query(30000, ge=3000, le=60000), authorization: str = Header("")):
    auth(authorization, "admin")
    return await asyncio.to_thread(ai.retrain, rows)
@app.websocket("/ws")
async def live(ws: WebSocket):
    await ws.accept(); WS[0] += 1
    try:
        while True:
            await ws.send_json(await asyncio.to_thread(state)); await asyncio.sleep(2)
    except (WebSocketDisconnect, RuntimeError): pass
    finally: WS[0] -= 1
