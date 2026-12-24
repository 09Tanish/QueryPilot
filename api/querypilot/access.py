import hashlib
import re
import secrets
from collections import Counter
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException
from sqlalchemy import delete, select

from .store import Login, Target, User, Workspace, now

hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_hex())
COOKIE = "qp_session"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Limits:
    def __init__(self, redis):
        self.redis = redis
        self.lock = Lock()
        self.minute = 0
        self.counts = Counter()

    def check(self, scope, count):
        minute = now() // 60
        if self.redis:
            key = f"qp:{digest(scope)}:{minute}"
            hits = self.redis.pipeline().incr(key).expire(key, 120).execute()[0]
        else:
            with self.lock:
                if self.minute != minute:
                    self.counts.clear()
                    self.minute = minute
                self.counts[scope] += 1
                hits = self.counts[scope]
        if hits > count:
            raise HTTPException(429, "Too many requests. Retry in a minute.")


def new_workspace(db, user, name):
    space = Workspace(name=name, owner=user.id)
    db.add(space)
    db.flush()
    db.add(Target(workspace=space.id))
    db.commit()
    return space


def register(db, email, password):
    if password is not None and (
        not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
        or not 12 <= len(password) <= 128
    ):
        raise HTTPException(422, "Enter a valid email and a 12–128 character password.")
    user = User(email=email, password=hasher.hash(password) if password else None)
    db.add(user)
    db.flush()
    new_workspace(db, user, "My workspace")
    return user


def verify(db, email, password):
    user = db.scalar(select(User).where(User.email == email))
    try:
        valid = hasher.verify(
            user.password if user and user.password else dummy, password
        )
    except VerifyMismatchError:
        valid = False
    if not valid or not user or not user.password:
        raise HTTPException(401, "Invalid email or password.")
    return user


def sign_in(db, user, response, production):
    token = secrets.token_urlsafe(32)
    ttl = 43200
    db.execute(delete(Login).where(Login.expires <= now()))
    db.add(Login(digest=digest(token), user_id=user.id, expires=now() + ttl))
    db.commit()
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        secure=production,
        samesite="strict",
        max_age=ttl,
        path="/api",
    )


def current(db, request):
    session = db.get(Login, digest(request.cookies.get(COOKIE, "")))
    if not session or session.expires <= now():
        raise HTTPException(401, "Sign in to continue.")
    return db.get(User, session.user_id)


def workspace(db, user, wid):
    space = db.get(Workspace, wid)
    if not space or user.id != space.owner:
        raise HTTPException(404, "Workspace unavailable.")
    return space


def target(db, user, wid, tid):
    workspace(db, user, wid)
    item = db.get(Target, tid)
    if not item or item.workspace != wid:
        raise HTTPException(404, "Connection unavailable.")
    return item
