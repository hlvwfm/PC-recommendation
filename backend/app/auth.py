"""Xác thực JWT và refresh token luân chuyển."""
import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import RefreshToken, User

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher()
SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
router = APIRouter(prefix="/auth", tags=["Tài khoản"])


class Login(BaseModel):
    email: str = Field(min_length=3,max_length=254)
    password: str = Field(min_length=8,max_length=128)


class Signup(Login):
    name: str = Field(min_length=2,max_length=100)
    password: str = Field(min_length=10,max_length=128)


class RefreshInput(BaseModel):
    refresh_token: str = Field(min_length=40,max_length=128)


class Profile(BaseModel):
    name: str = Field(min_length=2,max_length=100)


class ChangePassword(BaseModel):
    current_password: str = Field(min_length=8,max_length=128)
    new_password: str = Field(min_length=10,max_length=128)


def public(user: User) -> dict:
    return dict(id=user.id,email=user.email,name=user.name,role=user.role,enabled=user.enabled)


def authenticate(credentials: HTTPAuthorizationCredentials | None, db: Session) -> User:
    try:
        if credentials:
            data = jwt.decode(credentials.credentials,SECRET,algorithms=["HS256"],
                              issuer="pc-insight-ai",options={"require":["sub","exp","iat"]})
            user = db.get(User,int(data["sub"]))
            if user and user.enabled:
                return user
    except (jwt.InvalidTokenError,ValueError):
        pass
    raise HTTPException(401,"Hãy đăng nhập để tiếp tục.",headers={"WWW-Authenticate":"Bearer"})


def get_user(db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None,Depends(bearer)]) -> User:
    return authenticate(credentials,db)


def get_admin(user: Annotated[User,Depends(get_user)]) -> User:
    if user.role!="admin":
        raise HTTPException(403,"Tài khoản chưa có quyền quản trị.")
    return user


Current = Annotated[User,Depends(get_user)]
Admin = Annotated[User,Depends(get_admin)]


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def issue(db: Session,user: User) -> dict:
    now = datetime.now(timezone.utc)
    access = jwt.encode({"sub":str(user.id),"iss":"pc-insight-ai","iat":now,"exp":now+timedelta(minutes=25)},
                        SECRET,algorithm="HS256")
    refresh = secrets.token_urlsafe(48)
    db.add(RefreshToken(digest=digest(refresh),user_id=user.id,expires_at=(now+timedelta(days=14)).replace(tzinfo=None)))
    db.commit()
    return {"access_token":access,"refresh_token":refresh,"user":public(user)}


@router.post("/register",status_code=201)
def register(body: Signup, db: Db) -> dict:
    email = body.email.strip().casefold()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email) or len(body.name.strip())<2:
        raise HTTPException(422,"Kiểm tra lại email và tên hiển thị.")
    user = User(email=email,name=body.name.strip(),password_hash=hasher.hash(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,"Email này đã được đăng ký.") from None
    return issue(db,user)


@router.post("/login")
def login(body: Login, db: Db) -> dict:
    user = db.scalar(select(User).where(User.email==body.email.strip().casefold()))
    try:
        if user and user.enabled and hasher.verify(user.password_hash,body.password):
            if hasher.check_needs_rehash(user.password_hash):
                user.password_hash=hasher.hash(body.password)
            return issue(db,user)
    except VerificationError:
        pass
    raise HTTPException(401,"Email hoặc mật khẩu chưa đúng.")


@router.post("/refresh")
def refresh(body: RefreshInput, db: Db) -> dict:
    token = db.get(RefreshToken,digest(body.refresh_token),with_for_update=True)
    if token and not token.revoked and token.expires_at > datetime.now(timezone.utc).replace(tzinfo=None):
        user = db.get(User,token.user_id)
        if user and user.enabled:
            token.revoked = True
            return issue(db,user)
    raise HTTPException(401,"Phiên đăng nhập đã hết hạn.")


@router.post("/logout",status_code=204)
def logout(body: RefreshInput, db: Db) -> None:
    token = db.get(RefreshToken,digest(body.refresh_token),with_for_update=True)
    if token:
        token.revoked=True
        db.commit()


@router.get("/me")
def me(user: Current) -> dict:
    return public(user)


@router.patch("/me")
def profile(body: Profile, user: Current, db: Db) -> dict:
    if len(body.name.strip())<2:
        raise HTTPException(422,"Tên hiển thị quá ngắn.")
    user.name=body.name.strip()
    db.commit()
    return public(user)


@router.post("/password",status_code=204)
def password(body: ChangePassword, user: Current, db: Db) -> None:
    try:
        if not hasher.verify(user.password_hash,body.current_password):
            raise VerificationError
    except VerificationError:
        raise HTTPException(422,"Mật khẩu hiện tại chưa đúng.") from None
    user.password_hash=hasher.hash(body.new_password)
    for token in db.scalars(select(RefreshToken).where(RefreshToken.user_id==user.id)):
        token.revoked=True
    db.commit()
