from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from .database import get_db
from .models import User
from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(401, "المستخدم غير موجود أو غير فعال")
    return user

def require_staff(user=Depends(current_user)):
    if user.role not in ("admin", "employee"):
        raise HTTPException(403, "هذه العملية متاحة للموظفين والمسؤول فقط")
    return user

def require_admin(user=Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "هذه العملية متاحة للمسؤول فقط")
    return user
