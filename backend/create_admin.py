from getpass import getpass
from sqlalchemy.orm import Session
from main import add_user, engine
with Session(engine) as db:
    add_user(db, input("Admin username: "), getpass("Password: "), "admin")
print("Administrator created")
