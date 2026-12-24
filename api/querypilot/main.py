import logging
import os
from contextlib import asynccontextmanager
from typing import Literal

from cryptography.fernet import InvalidToken
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import access, catalog, reviews
from .generation import generate
from .intelligence import Problem, analyze, validate
from .sample import STARTER
from .store import (
    Event,
    Login,
    Revision,
    Source,
    StatementId,
    Store,
    Target,
    Verification,
    Workspace,
    uid,
)
from .targets import connect, execute, schema, statement


class Auth(BaseModel):
    mode: Literal["register", "login", "demo"]
    email: str = Field(default="", max_length=254)
    password: str = Field(default="", max_length=128)


class Name(BaseModel):
    name: str = Field(min_length=1, max_length=64, pattern=r"\S")


class Save(Name):
    question: str = Field(default="", max_length=1500)
    verify: StrictBool = False
    schema_version: str = Field(default="", max_length=64)
    sql: str = Field(min_length=1, max_length=8000)
    notes: str = Field(default="", max_length=4000)


class Query(BaseModel):
    action: Literal["analyze", "run", "plan", "profile", "generate"]
    sql: str = Field(default="", max_length=8000)
    prompt: str = Field(default="", max_length=1500)
    approved: StrictBool = False
    review_id: str = Field(default="", max_length=64)
    remote: StrictBool = False
    scope: list[str] = Field(default_factory=list, max_length=100)
    preview_id: str = Field(default="", max_length=64)


def create_app():
    store = Store()
    limits = access.Limits(store.redis)
    demo_url = f"sqlite:///{store.demo}"
    # This fixed fixture is computed at startup, never from a draft or a saved query.
    with connect(demo_url) as conn:
        tables = schema(conn)
        fixture = execute(
            conn, validate(STARTER, "sqlite", tables), "sqlite", tables, "run"
        )

    @asynccontextmanager
    async def lifespan(app):
        yield
        store.engine.dispose()
        if store.redis:
            store.redis.close()

    app = FastAPI(
        lifespan=lifespan, openapi_url=None if store.production else "/openapi.json"
    )
    app.state.store = store

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            if (
                request.headers.get("x-querypilot") != "1"
                or request.headers.get("sec-fetch-site") == "cross-site"
            ):
                return JSONResponse({"detail": "Use the same-origin application."}, 403)
            if (
                request.method == "POST"
                and request.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                return JSONResponse({"detail": "JSON required."}, 415)
            size = request.headers.get("content-length", "0")
            if not size.isdigit() or len(size) > 6 or int(size) > 65536:
                return JSONResponse({"detail": "Request too large."}, 413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(RequestValidationError)
    async def bad_input(request, exc):
        return JSONResponse(
            {"detail": "Check your input. SQL is limited to 8,000 characters."}, 422
        )

    @app.exception_handler(Problem)
    async def issue(request, exc):
        return JSONResponse({"detail": exc.detail}, 422)

    @app.exception_handler(IntegrityError)
    async def conflict(request, exc):
        return JSONResponse({"detail": "This record already exists."}, 409)

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        logging.error("Request failed (%s)", type(exc).__name__)
        return JSONResponse(
            {"detail": "Operation failed. Retry or check the service configuration."},
            500,
        )

    def session():
        with store.session() as db:
            yield db

    def logged(request: Request, db=Depends(session)):
        return access.current(db, request)

    def endpoint(wid: str, tid: str, db=Depends(session), user=Depends(logged)):
        return access.target(db, user, wid, tid)

    def source(db, user, sid):
        item = db.get(Source, sid)
        if not item or item.owner != user.id or not item.secret:
            raise HTTPException(404, "Source unavailable.")
        return item

    def resolve(db, user, item):
        if item.source is None:
            return demo_url, "sqlite"
        entry = source(db, user, item.source)
        try:
            return store.cipher.decrypt(entry.secret.encode()).decode(), entry.dialect
        except InvalidToken:
            raise Problem("Connection key unavailable. Contact the operator.") from None

    def audit(db, user, item, action, status="ok", fingerprint=None, result=None):
        event = Event(
            user_id=user.id, target=item.id, action=action, status=status, sql=None
        )
        if result is not None:
            event.duration = result["duration"]
            event.rows = len(result["rows"]) if action == "run" else None
        db.add(event)
        if fingerprint:
            db.flush()
            db.add(StatementId(event_id=event.id, fingerprint=fingerprint))
        db.commit()

    @app.get("/health")
    def health(db=Depends(session)):
        db.execute(select(1))
        if store.redis:
            store.redis.ping()
        return {"status": "ok"}

    @app.get("/api/config")
    def config():
        return dict(local=not store.production, model=bool(os.getenv("OPENAI_API_KEY")))

    @app.post("/api/auth")
    def signin(data: Auth, request: Request, response: Response, db=Depends(session)):
        email = data.email.strip().lower()
        limits.check("auth:" + request.client.host, 30)
        limits.check("account:" + email, 10)
        if data.mode == "login":
            user = access.verify(db, email, data.password)
        elif store.production:
            raise HTTPException(403, "Only provisioned accounts can sign in.")
        elif data.mode == "register":
            user = access.register(db, email, data.password)
        else:
            user = access.register(db, uid() + "@demo.invalid", None)
        access.sign_in(db, user, response, store.production)
        return {"id": user.id}

    @app.post("/api/logout")
    def logout(request: Request, response: Response, db=Depends(session)):
        item = db.get(Login, access.digest(request.cookies.get(access.COOKIE, "")))
        if item:
            db.delete(item)
            db.commit()
        response.delete_cookie(access.COOKIE, path="/api")
        return {"ok": True}

    @app.get("/api/me")
    def me(db=Depends(session), user=Depends(logged)):
        sources = {
            s.id: dict(id=s.id, name=s.name, dialect=s.dialect)
            for s in db.scalars(
                select(Source).where(Source.owner == user.id, Source.secret != "")
            )
        }
        spaces = []
        for w in db.scalars(
            select(Workspace)
            .where(Workspace.owner == user.id)
            .order_by(Workspace.created, Workspace.id)
        ):
            targets = []
            for t in db.scalars(select(Target).where(Target.workspace == w.id)):
                entry = (
                    sources.get(t.source)
                    if t.source
                    else dict(name="Commerce DB", dialect="sqlite")
                )
                if entry:
                    targets.append(
                        {
                            **entry,
                            "source": t.source,
                            "id": t.id,
                            "capabilities": catalog.capabilities(entry["dialect"]),
                        }
                    )
            spaces.append(
                dict(
                    id=w.id,
                    name=w.name,
                    targets=sorted(targets, key=lambda t: t["source"] is not None),
                )
            )
        return dict(
            id=user.id,
            email=user.email if user.password else None,
            spaces=spaces,
            sources=list(sources.values()),
        )

    @app.post("/api/workspaces")
    def create(data: Name, db=Depends(session), user=Depends(logged)):
        limits.check("new:" + user.id, 10)
        space = access.new_workspace(db, user, data.name.strip())
        return {"id": space.id}

    @app.post("/api/w/{wid}/attach/{sid}")
    def attach(wid: str, sid: str, db=Depends(session), user=Depends(logged)):
        access.workspace(db, user, wid)
        entry = source(db, user, sid)
        item = Target(workspace=wid, source=entry.id)
        db.add(item)
        db.flush()
        audit(db, user, item, "attach")
        return {"id": item.id}

    path = "/api/w/{wid}/{tid}"

    @app.get(path + "/schema")
    def explore(item=Depends(endpoint), db=Depends(session), user=Depends(logged)):
        limits.check("read:" + user.id, 90)
        try:
            url, dialect = resolve(db, user, item)
            with connect(url, store.production) as conn:
                result = schema(conn)
        except Problem:
            audit(db, user, item, "schema", "error")
            raise
        snapshot = catalog.refresh(db, item, result)
        audit(db, user, item, "schema")
        starter = None if item.source else dict(sql=STARTER, result=fixture)
        return dict(tables=result, starter=starter, **snapshot)

    @app.post(path + "/test")
    def test_connection(
        item=Depends(endpoint), db=Depends(session), user=Depends(logged)
    ):
        limits.check("read:" + user.id, 90)
        try:
            url, dialect = resolve(db, user, item)
            with connect(url, store.production) as conn:
                tables = schema(conn)
                conn.exec_driver_sql("SELECT 1").scalar_one()
        except Problem:
            audit(db, user, item, "test", "error")
            raise
        audit(db, user, item, "test")
        return {"tables": len(tables), "capabilities": catalog.capabilities(dialect)}

    @app.post(path + "/revoke")
    def revoke(item=Depends(endpoint), db=Depends(session), user=Depends(logged)):
        if not item.source:
            raise Problem("The built-in sample cannot be revoked.")
        entry = source(db, user, item.source)
        entry.secret = ""
        for linked in db.scalars(select(Target).where(Target.source == entry.id)):
            db.add(
                Event(user_id=user.id, target=linked.id, action="revoke", status="ok")
            )
        db.commit()
        return {"revoked": True}

    def preview(item, tables, data, dialect):
        chosen = catalog.scoped(tables, data.scope)
        payload = {"dialect": dialect, "tables": chosen, "question": data.prompt}
        return {
            "payload": payload,
            "preview_id": catalog.version([item.id, catalog.version(tables), payload]),
        }

    @app.post(path + "/preview")
    def preview_context(
        data: Query, item=Depends(endpoint), db=Depends(session), user=Depends(logged)
    ):
        limits.check("read:" + user.id, 90)
        url, dialect = resolve(db, user, item)
        with connect(url, store.production) as conn:
            result = preview(item, schema(conn), data, dialect)
        audit(db, user, item, "preview")
        return result

    @app.post(path + "/review")
    def review(
        data: Query,
        request: Request,
        item=Depends(endpoint),
        db=Depends(session),
        user=Depends(logged),
    ):
        limits.check("read:" + user.id, 90)
        try:
            if data.action not in ("run", "profile", "plan"):
                raise Problem("Choose an execution operation.")
            url, dialect = resolve(db, user, item)
            with connect(url, store.production) as conn:
                tables = schema(conn)
                effective = statement(
                    validate(data.sql, dialect, tables), dialect, data.action
                )
            key = reviews.binding(
                request.cookies[access.COOKIE],
                user,
                item,
                url,
                data.action,
                data.sql,
                effective,
                tables,
            )
            row = reviews.issue(db, key)
            audit(db, user, item, "review")
            return {"review_id": row.id, "effective": effective, "expires": row.expires}
        except Problem:
            audit(db, user, item, "review", "error")
            raise

    @app.post(path + "/query")
    def query(
        data: Query,
        request: Request,
        item=Depends(endpoint),
        db=Depends(session),
        user=Depends(logged),
    ):
        limits.check("read:" + user.id, 90)
        action = data.action
        try:
            if action in ("run", "plan", "profile") and not data.approved:
                raise Problem(
                    "Review and approve the query before running or planning it."
                )
            if action == "generate":
                limits.check("generate:" + user.id, 10)
                if data.remote and not user.password:
                    raise Problem(
                        "Sign in with a registered account to use the remote model."
                    )
            url, dialect = resolve(db, user, item)
            with connect(url, store.production) as conn:
                tables = schema(conn)
                if action != "generate":
                    tree = validate(data.sql, dialect, tables)
                    if action == "analyze":
                        result = analyze(tree, dialect, tables)
                    else:
                        effective = statement(tree, dialect, action)
                        key = reviews.binding(
                            request.cookies[access.COOKIE],
                            user,
                            item,
                            url,
                            action,
                            data.sql,
                            effective,
                            tables,
                        )
                        reviews.consume(db, data.review_id, key)
                        result = execute(conn, tree, dialect, tables, action)
            if action == "generate":
                if data.remote:
                    context = preview(item, tables, data, dialect)
                    if data.preview_id != context["preview_id"]:
                        raise Problem(
                            "The prompt, selection or schema changed. Preview again before sending."
                        )
                    tables = context["payload"]["tables"]
                result = generate(
                    data.prompt, dialect, tables, item.source is None, data.remote
                )
        except Problem:
            audit(db, user, item, action, "error")
            raise
        executed = action in ("run", "profile", "plan")
        audit(
            db,
            user,
            item,
            action,
            fingerprint=store.fingerprint(item.id, effective) if executed else None,
            result=result if executed else None,
        )
        return result

    @app.post(path + "/save")
    def save(
        data: Save, item=Depends(endpoint), db=Depends(session), user=Depends(logged)
    ):
        limits.check("save:" + user.id, 40)
        if data.verify:
            if not data.question.strip():
                raise Problem("Enter the business question you have checked.")
            url, dialect = resolve(db, user, item)
            with connect(url, store.production) as conn:
                tables = schema(conn)
            if data.schema_version != catalog.version(tables):
                raise Problem(
                    "Schema changed. Refresh the schema and check the answer again."
                )
            validate(data.sql, dialect, tables)
        row = Revision(
            target=item.id,
            name=data.name.strip(),
            sql=store.seal(data.sql),
            notes=store.seal(data.notes),
        )
        db.add(row)
        if data.verify:
            db.flush()
            db.add(
                Verification(
                    revision_id=row.id,
                    owner=user.id,
                    question=store.seal(data.question.strip()),
                    schema_version=data.schema_version,
                )
            )
        audit(db, user, item, "verify" if data.verify else "save")
        return dict(id=row.id)

    @app.get(path + "/activity")
    def activity(item=Depends(endpoint), db=Depends(session), user=Depends(logged)):
        def recent(cls):
            return db.scalars(
                select(cls)
                .where(cls.target == item.id)
                .order_by(cls.id.desc())
                .limit(200)
            )

        versions = list(recent(Revision))
        verified = {
            v.revision_id: v
            for v in db.scalars(
                select(Verification).where(
                    Verification.owner == user.id,
                    Verification.revision_id.in_([r.id for r in versions]),
                )
            )
        }
        version = None
        if verified:
            limits.check("read:" + user.id, 90)
            try:
                url, _ = resolve(db, user, item)
                with connect(url, store.production) as conn:
                    version = catalog.version(schema(conn))
            except (Problem, HTTPException):
                pass
        return dict(
            events=[
                dict(
                    id=e.id,
                    action=e.action,
                    fingerprint=fp,
                    at=e.at,
                    duration=e.duration,
                    rows=e.rows,
                    status=e.status,
                )
                for e, fp in db.execute(
                    select(Event, StatementId.fingerprint)
                    .outerjoin(StatementId)
                    .where(Event.target == item.id)
                    .order_by(Event.id.desc())
                    .limit(200)
                )
            ],
            saved=[
                dict(
                    id=r.id,
                    name=r.name,
                    sql=store.unseal(r.sql),
                    at=r.at,
                    notes=store.unseal(r.notes),
                    question=store.unseal(verified[r.id].question)
                    if r.id in verified
                    else None,
                    verification=(
                        "unchecked"
                        if version is None
                        else "verified"
                        if verified[r.id].schema_version == version
                        else "stale"
                    )
                    if r.id in verified
                    else None,
                )
                for r in versions
            ],
        )

    return app
