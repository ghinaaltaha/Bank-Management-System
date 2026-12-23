from sqlalchemy import select
from app.database import Base, engine, SessionLocal
from app.models import User
from app.security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    if db.scalar(select(User).where(User.username == "admin")):
        print("Admin already exists: username=admin")
    else:
        user = User(username="admin", email="admin@bank.local", password_hash=hash_password("Admin@12345"), role="admin")
        db.add(user); db.commit()
        print("Created admin account")
        print("Username: admin")
        print("Password: Admin@12345")
        print("Change this password for any real deployment.")
finally:
    db.close()
