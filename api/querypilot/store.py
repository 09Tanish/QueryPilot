import hmac
import os
import time
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet
from sqlalchemy import JSON, ForeignKey, Text, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def uid():
    return uuid4().hex


def now():
    return int(time.time())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str | None]


class Login(Base):
    __tablename__ = "sessions"
    digest: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[int]


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str]
    created: Mapped[int] = mapped_column(default=now)


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str]
    dialect: Mapped[str]
    secret: Mapped[str] = mapped_column(Text)


class Target(Base):
    __tablename__ = "targets"
    __table_args__ = (UniqueConstraint("workspace", "source"),)
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    workspace: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), index=True)
    source: Mapped[str | None] = mapped_column(ForeignKey("sources.id"))


class Revision(Base):
    __tablename__ = "revisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    target: Mapped[str] = mapped_column(ForeignKey("targets.id"), index=True)
    name: Mapped[str]
    sql: Mapped[str] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text)
    at: Mapped[int] = mapped_column(default=now)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    target: Mapped[str] = mapped_column(ForeignKey("targets.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    at: Mapped[int] = mapped_column(default=now)
    action: Mapped[str]
    status: Mapped[str]
    sql: Mapped[str | None] = mapped_column(Text)
    duration: Mapped[float | None]
    rows: Mapped[int | None]


class StatementId(Base):
    __tablename__ = "statement_ids"
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), primary_key=True)
    fingerprint: Mapped[str]


class Store:
    def fingerprint(self, target, sql):
        return hmac.digest(
            self.analytics_key, (target + "|" + sql).encode(), "sha256"
        ).hex()[:20]

    def seal(self, text):
        return "qp:v1:" + self.cipher.encrypt(text.encode()).decode()

    def unseal(self, value):
        if value.startswith("qp:v1:"):
            return self.cipher.decrypt(value[6:].encode()).decode()
        return value  # Legacy plaintext versions remain readable.

    def __init__(self):
        mode = os.getenv("QP_MODE", "local")
        if mode not in ("local", "production"):
            raise RuntimeError("Set QP_MODE to local or production")
        self.production = mode == "production"
        self.root = Path(os.getenv("QP_STATE", ".state")).resolve()
        self.root.mkdir(exist_ok=True, parents=True, mode=0o700)
        url = os.getenv("QP_DATABASE_URL") or f"sqlite:///{self.root}/app.db"
        key = os.getenv("QP_KEY")
        self.redis = None
        if self.production:
            if not (
                key
                and url.startswith("postgresql+psycopg://")
                and os.getenv("QP_REDIS_URL")
            ):
                raise RuntimeError("Production requires QP_KEY, PostgreSQL and Redis")
            from redis import Redis

            self.redis = Redis.from_url(
                os.environ["QP_REDIS_URL"], socket_timeout=2, socket_connect_timeout=2
            )
            self.redis.ping()
        if not key:
            path = self.root / "key"
            if not path.exists():
                with path.open("xb") as f:
                    path.chmod(0o600)
                    f.write(Fernet.generate_key())
            key = path.read_bytes()
        self.cipher = Fernet(key)
        self.analytics_key = hmac.digest(
            key.encode() if isinstance(key, str) else key,
            b"QueryPilot analytics v1",
            "sha256",
        )
        self.engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
        self.session = sessionmaker(self.engine, expire_on_commit=False)
        Base.metadata.create_all(self.engine)
        self.demo = self.root / "commerce.db"
        from .sample import seed

        seed(self.demo)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(primary_key=True, default=uid)
    binding: Mapped[str]
    expires: Mapped[int] = mapped_column(index=True)


class Catalog(Base):
    __tablename__ = "catalog_signatures"
    target: Mapped[str] = mapped_column(ForeignKey("targets.id"), primary_key=True)
    signatures: Mapped[dict] = mapped_column(JSON)
    checked: Mapped[int]


class Verification(Base):
    __tablename__ = "verified_questions"
    revision_id: Mapped[int] = mapped_column(
        ForeignKey("revisions.id"), primary_key=True
    )
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"))
    question: Mapped[str] = mapped_column(Text)
    schema_version: Mapped[str]
