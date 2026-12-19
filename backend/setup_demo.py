"""Creates demo portal accounts and trips on the two main routes."""
import json, os, time
from sqlalchemy import select
from sqlalchemy.orm import Session
from main import Bus, Route, Trip, User, engine, hasher, seed

demo_passwords = {
    "admin": os.getenv("DEMO_ADMIN_PASSWORD", ""),
    "driver1": os.getenv("DEMO_DRIVER1_PASSWORD", ""),
    "driver2": os.getenv("DEMO_DRIVER2_PASSWORD", ""),
    "passenger1": os.getenv("DEMO_PASSENGER_PASSWORD", ""),
}
missing_passwords = [name for name, password in demo_passwords.items() if not password]
if missing_passwords:
    raise SystemExit("Set DEMO_*_PASSWORD values in backend/.env before running setup_demo.py")

seed()
far = [("Mysuru CBS",0,12.3089,76.6535),("Mandya",45,12.5223,76.8975),("Maddur",65,12.5843,77.045),("Channapatna",85,12.6518,77.2067),("Ramanagara",98,12.7209,77.281),("Kengeri",132,12.9081,77.4857)]
city = [("Nazarbad",1.5,12.3095,76.665),("Teresian Circle",3,12.2990,76.664),("Devegowda Circle",5,12.3275,76.681)]
routes = [("Mysuru - Bengaluru KSRTC Bus Station", far[:1]+city+far[1:]+[("Bengaluru KSRTC Bus Station",148,12.9776,77.5714)], "KA-09-DEMO-A", "driver1"),
          ("Mysuru - Manipal Hospital Bengaluru", far+[("Nayandahalli",137,12.9416,77.5206),("Manipal Hospital",156,12.9592,77.6494)], "KA-09-DEMO-B", "driver2")]
with Session(engine) as db:
    for name, stops, number, driver in routes:
        if not db.scalar(select(Bus).where(Bus.number == number)):
            route = db.scalar(select(Route).where(Route.name == name))
            route.stops = json.dumps([dict(zip(("name","km","lat","lng"), x)) for x in stops])
            for old in db.scalars(select(Bus).where(Bus.driver == driver)): old.driver = ""
            bus = Bus(number=number, name=name.split(" - ")[1] + " Express", driver=driver); db.add(bus); db.flush()
            db.add(Trip(bus_id=bus.id, route_id=route.id, speed=45, started=time.time()))
    db.commit()
    for name, role, password in [
        ("admin", "admin", demo_passwords["admin"]),
        ("driver1", "driver", demo_passwords["driver1"]),
        ("driver2", "driver", demo_passwords["driver2"]),
        ("passenger1", "passenger", demo_passwords["passenger1"]),
    ]:
        if db.scalar(select(User).where(User.username == name)):
            print(f"{name}: already exists, password unchanged")
        else:
            db.add(User(username=name, password_hash=hasher.hash(password), role=role))
            print(f"{role:10} username: {name:11} password: {password}")
    db.commit()
