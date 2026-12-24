import json
import os

import httpx
import pytest
from fastapi.testclient import TestClient

from querypilot.intelligence import Problem, validate
from querypilot.main import create_app
from querypilot.sample import STARTER
from querypilot.store import Source, Store
from querypilot.targets import check_url, connect, execute, schema


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("QP_STATE", str(tmp_path))
    monkeypatch.setenv("QP_MODE", "local")
    for var in ["QP_DATABASE_URL", "QP_KEY", "OPENAI_API_KEY"]:
        monkeypatch.delenv(var, raising=False)
    return create_app()


def sign(c, mode="demo"):
    res = c.post(
        "/api/auth",
        json={
            "mode": mode,
            "email": "pilot@example.org",
            "password": "test-fixture-only",
        },
    )
    assert res.is_success, res.text
    user = c.get("/api/me").json()
    w = user["spaces"][0]
    return "/api/w/" + w["id"] + "/" + w["targets"][0]["id"]


@pytest.fixture
def client(app):
    with TestClient(app, headers={"X-QueryPilot": "1"}) as c:
        yield c, sign(c)


def test_identity(app):
    with TestClient(app) as c:
        assert c.get("/api/me").status_code == 403
        c.headers["X-QueryPilot"] = "1"
        assert c.get("/api/me").status_code == 401
        assert (
            c.get("/api/me", headers={"Sec-Fetch-Site": "cross-site"}).status_code
            == 403
        )
        a = sign(c, "register")
        assert "httponly" in str(c.cookies.jar._cookies).lower()
        c.post("/api/logout", json={})
        assert c.get(a + "/activity").status_code == 401
        assert sign(c, "login") == a


def test_workspace_isolation(client):
    c, base = client
    c.post(base + "/save", json={"name": "A", "sql": "SELECT 1"})
    wid = c.post("/api/workspaces", json={"name": "Second"}).json()["id"]
    mixed = "/api/w/" + wid + "/" + base.split("/")[-1]
    assert c.get(mixed + "/schema").status_code == 404
    sign(c)
    for path in ["schema", "activity"]:
        assert c.get(base + "/" + path).status_code == 404
    assert (
        c.post(
            base + "/query", json={"sql": "SELECT 1", "action": "run", "approved": True}
        ).status_code
        == 404
    )


def reviewed(c, base, sql, action="run"):
    payload = {"action": action, "sql": sql}
    r = c.post(base + "/review", json=payload)
    assert r.is_success, r.text
    return {**payload, "approved": True, "review_id": r.json()["review_id"]}


def test_schema_and_comparison(client):
    c, base = client
    details = c.get(base + "/schema").json()
    assert (
        next(t for t in details["tables"] if t["name"] == "orders")["foreign"][0][
            "table"
        ]
        == "customers"
    )
    info = c.post(base + "/query", json={"action": "analyze", "sql": STARTER}).json()
    assert info["candidate"] and info["indexes"]
    for sql in [STARTER, info["candidate"]]:
        result = c.post(base + "/query", json=reviewed(c, base, sql)).json()
        assert result["rows"] == details["starter"]["result"]["rows"]
        assert c.post(base + "/query", json=reviewed(c, base, sql, "plan")).json()[
            "plan"
        ]
        c.post(
            base + "/save", json={"name": "top", "sql": sql, "notes": info["advice"][0]}
        )
    data = c.get(base + "/activity").json()
    assert len(data["saved"]) == 2 and data["saved"][0]["sql"] == info["candidate"]
    assert len([e for e in data["events"] if e["action"] == "run"]) == 2
    assert "Elena Rossi" not in str(data)


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "SELECT 1; SELECT 2",
        "SELECT * FROM sqlite_master",
        "WITH deleted AS (DELETE FROM orders RETURNING id) SELECT * FROM deleted",
        "PRAGMA table_info(orders)",
        "SELECT randomblob(1000000)",
        "SELECT * FROM foo.orders",
        "SELECT * INTO output FROM orders",
        "SELECT * FROM customers CROSS JOIN orders",
        "SELECT * FROM customers FOR UPDATE",
        "SELECT load_extension('example')",
        "SELECT * FROM orders WHERE",
    ],
)
def test_read_only(client, sql):
    c, base = client
    res = c.post(base + "/query", json={"action": "run", "sql": sql, "approved": True})
    assert res.status_code == 422, res.text
    assert c.get(base + "/activity").json()["events"][0]["status"] == "error"


@pytest.mark.parametrize("action", ["run", "plan", "profile"])
def test_approval(client, action):
    c, base = client
    assert (
        c.post(base + "/query", json={"action": action, "sql": STARTER}).status_code
        == 422
    )


def test_typo_and_limits(client):
    c, base = client
    res = c.post(
        base + "/query", json={"action": "analyze", "sql": "SELECT nme FROM customers"}
    ).json()["detail"]
    assert res["line"] == 1 and res["suggestion"] == "SELECT name FROM customers"
    bounded = c.post(
        base + "/query",
        json=reviewed(c, base, "SELECT * FROM orders"),
    ).json()
    assert len(bounded["rows"]) == 200 and bounded["truncated"]


@pytest.mark.parametrize(
    "prompt",
    [
        "monthly completed orders by creation date",
        "orders by status",
        "top 5 customers by completed order revenue",
        "count products",
        "show 3 reviews",
    ],
)
def test_local(client, prompt):
    c, base = client
    output = c.post(base + "/query", json={"action": "generate", "prompt": prompt})
    assert output.is_success, output.text
    assert c.get(base + "/activity").json()["events"][0]["action"] == "generate"
    res = c.post(
        base + "/query",
        json=reviewed(c, base, output.json()["sql"]),
    )
    assert res.json()["rows"]


def test_model_contract_and_no_automatic_execution(app, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    reply = {"sql": "SELECT id FROM orders", "explanation": "Show order IDs"}

    def respond(url, **kw):
        assert json.loads(kw["json"]["input"]) == preview["payload"]
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": json.dumps(reply)}],
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx, "post", respond)
    with TestClient(app, headers={"X-QueryPilot": "1"}) as c:
        base = sign(c, "register")
        body = {
            "action": "generate",
            "prompt": "order IDs",
            "remote": True,
            "scope": ["orders"],
        }
        assert c.post(base + "/query", json=body).status_code == 422
        preview = c.post(base + "/preview", json=body).json()
        assert "customers" not in str(preview) and "Rossi" not in str(preview)
        body["preview_id"] = preview["preview_id"]
        assert (
            c.post(base + "/query", json={**body, "prompt": "different"}).status_code
            == 422
        )
        assert c.post(base + "/query", json=body).json() == reply
        reply["sql"] = "DELETE FROM orders"
        assert c.post(base + "/query", json=body).status_code == 422
        assert all(
            e["action"] in ("generate", "preview")
            for e in c.get(base + "/activity").json()["events"]
        )


def test_encrypted_connections(app):
    store = app.state.store
    with TestClient(app, headers={"X-QueryPilot": "1"}) as c:
        base = sign(c, "register")
        url = f"sqlite:///{store.demo}"
        with store.session() as db:
            item = Source(
                owner=c.get("/api/me").json()["id"],
                name="Private",
                dialect="sqlite",
                secret=store.cipher.encrypt(url.encode()).decode(),
            )
            db.add(item)
            db.commit()
            assert str(store.demo) not in item.secret
        assert "secret" not in c.get("/api/me").text
        prefix = base.rsplit("/", 1)[0]
        tid = c.post(prefix + "/attach/" + item.id, json={}).json()["id"]
        assert c.get(prefix + "/" + tid + "/schema").json()["starter"] is None
        path = prefix + "/" + tid
        ticket = reviewed(c, path, STARTER)
        assert c.post(path + "/test", json={}).json()["tables"] == 7
        wid = c.post("/api/workspaces", json={"name": "Second"}).json()["id"]
        second = "/api/w/" + wid
        linked = (
            second + "/" + c.post(second + "/attach/" + item.id, json={}).json()["id"]
        )
        with TestClient(app, headers={"X-QueryPilot": "1"}) as stranger:
            sign(stranger)
            assert stranger.post(path + "/revoke", json={}).status_code == 404
        assert c.post(path + "/revoke", json={}).is_success
        assert c.post(path + "/query", json=ticket).status_code == 404
        assert c.post(linked + "/test", json={}).status_code == 404
        assert c.get(path + "/schema").status_code == 404
        assert not c.get("/api/me").json()["sources"]
        assert c.post(prefix + "/attach/" + item.id, json={}).status_code == 404
        other = sign(c).rsplit("/", 1)[0]
        assert c.post(other + "/attach/" + item.id, json={}).status_code == 404


def test_production_guardrails(monkeypatch, tmp_path):
    monkeypatch.setenv("QP_MODE", "production")
    monkeypatch.setenv("QP_STATE", str(tmp_path))
    monkeypatch.delenv("QP_KEY", raising=False)
    with pytest.raises(RuntimeError):
        Store()
    for url in [
        "mysql+pymysql://localhost/sales",
        "postgresql+psycopg://localhost/sales",
    ]:
        with pytest.raises(ValueError):
            check_url(url, True)


@pytest.mark.parametrize("dialect", ["postgres", "mysql"])
def test_live(dialect):
    url = os.getenv("QP_TEST_" + dialect.upper())
    if not url:
        pytest.skip("Set the integration DSN for this driver")
    with connect(url) as conn:
        tables = schema(conn)
        sql = "WITH ranked AS (SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS rn FROM items) SELECT id FROM ranked WHERE rn <= 2 ORDER BY id"
        tree = validate(sql, dialect, tables)
        assert execute(conn, tree, dialect, tables, "run")["rows"] == [[1], [2]]
        assert execute(conn, tree, dialect, tables, "plan")["plan"]
        if dialect == "postgres":
            assert conn.exec_driver_sql("SHOW transaction_read_only").scalar() == "on"
            assert (
                execute(conn, tree, dialect, tables, "profile")["plan"][0]["ms"]
                is not None
            )
        else:
            assert conn.exec_driver_sql("SELECT @@max_execution_time").scalar() == 5000
        with pytest.raises(Problem):
            validate("SELECT * FROM items FOR UPDATE", dialect, tables)


def test_exact_review_and_privacy(client, app, monkeypatch):
    from sqlalchemy import select

    from querypilot.store import Event

    c, base = client
    sql = "SELECT 'private_marker' AS label"
    body = reviewed(c, base, sql)
    for changes in [
        {"sql": "SELECT 9"},
        {"action": "plan"},
        {"review_id": ""},
        {"approved": False},
    ]:
        assert c.post(base + "/query", json={**body, **changes}).status_code == 422
    assert c.post(base + "/query", json=body).is_success
    assert c.post(base + "/query", json=body).status_code == 422
    assert "private_marker" not in c.get(base + "/activity").text
    with app.state.store.session() as db:
        assert all(e.sql is None for e in db.scalars(select(Event)))
    stale = reviewed(c, base, sql)
    monkeypatch.setattr("querypilot.reviews.now", lambda: 9999999999)
    assert c.post(base + "/query", json=stale).status_code == 422


def test_duplicate_dispatch(client):
    from concurrent.futures import ThreadPoolExecutor

    c, base = client
    body = reviewed(c, base, "SELECT 1")
    with ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(lambda _: c.post(base + "/query", json=body).status_code, range(2))
        ) == [200, 422]


def test_effective_limit_and_session(app):
    with TestClient(app, headers={"X-QueryPilot": "1"}) as c:
        base = sign(c, "register")
        res = c.post(
            base + "/review", json={"action": "run", "sql": "SELECT * FROM orders"}
        )
        assert "LIMIT 201" in res.json()["effective"]
        body = reviewed(c, base, "SELECT 1")
        sign(c, "login")
        assert c.post(base + "/query", json=body).status_code == 422


def test_saved_sql_encryption_and_statement_groups(app, client):
    from sqlalchemy import select

    from querypilot.store import Revision

    c, base = client
    sql = "SELECT 'private_marker'"
    c.post(base + "/save", json={"name": "result", "sql": sql, "notes": "private_note"})
    with app.state.store.session() as db:
        row = db.scalar(select(Revision))
        assert "private" not in row.sql + row.notes
    for _ in range(2):
        assert c.post(base + "/query", json=reviewed(c, base, sql)).is_success
    data = c.get(base + "/activity").json()
    assert (
        data["saved"][0]["sql"] == sql and data["saved"][0]["notes"] == "private_note"
    )
    marks = [e["fingerprint"] for e in data["events"] if e["action"] == "run"]
    assert marks[0] and marks[0] == marks[1]
    assert "private_marker" not in str(data["events"])


def test_schema_drift_and_review_invalidation(app, client):
    import sqlite3

    c, base = client
    first = c.get(base + "/schema").json()
    assert not any(first["changes"].values())
    ticket = reviewed(c, base, "SELECT id FROM orders")
    with sqlite3.connect(app.state.store.demo) as db:
        db.executescript(
            "CREATE TABLE catalog_test (id INTEGER PRIMARY KEY); CREATE INDEX idx_status ON orders(status);"
        )
    changed = c.get(base + "/schema").json()
    assert changed["version"] != first["version"]
    assert changed["changes"] == {
        "added": ["catalog_test"],
        "removed": [],
        "changed": ["orders"],
    }
    assert c.post(base + "/query", json=ticket).status_code == 422
    with sqlite3.connect(app.state.store.demo) as db:
        db.execute("DROP TABLE catalog_test")
    assert c.get(base + "/schema").json()["changes"]["removed"] == ["catalog_test"]
    assert not any(c.get(base + "/schema").json()["changes"].values())


def test_metadata_scope(client):
    c, base = client

    def preview(names):
        return c.post(
            base + "/preview",
            json={"action": "generate", "scope": names, "prompt": "summary"},
        )

    for names in ([], ["missing"], ["orders", "missing"]):
        assert preview(names).status_code == 422
    tables = preview(["orders", "customers"]).json()["payload"]["tables"]
    assert {t["name"] for t in tables} == {"orders", "customers"}
    assert (
        next(t for t in tables if t["name"] == "orders")["foreign"][0]["table"]
        == "customers"
    )
    assert all("indexes" not in t for t in tables)
    assert c.post(base + "/revoke", json={}).status_code == 422
    assert c.post(base + "/test", json={}).json()["capabilities"]["profile"] is False


@pytest.mark.parametrize("dialect", ["postgres", "mysql", "sqlite"])
def test_catalog_keys_and_indexes(dialect, tmp_path):
    from sqlalchemy import create_engine

    from querypilot.catalog import capabilities

    url = (
        "sqlite:///" + str(tmp_path / "catalog.db")
        if dialect == "sqlite"
        else os.getenv("QP_CATALOG_" + dialect.upper())
    )
    if not url:
        pytest.skip(
            "Provide disposable QP_CATALOG_* database for metadata DDL fixtures"
        )
    engine = create_engine(url)
    import uuid

    prefix = "qp_" + uuid.uuid4().hex[:8]
    parent = prefix + "_parent"
    child = prefix + "_child"
    with engine.begin() as conn:
        conn.exec_driver_sql(f"CREATE TABLE {parent} (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql(
            f"CREATE TABLE {child} (id INTEGER PRIMARY KEY, parent_id INTEGER, code INTEGER UNIQUE, FOREIGN KEY(parent_id) REFERENCES {parent}(id))"
        )
        conn.exec_driver_sql(f"CREATE INDEX {prefix}_idx ON {child}(parent_id)")
    try:
        with connect(url) as conn:
            table = next(t for t in schema(conn) if t["name"] == child)
            assert table["columns"][0]["pk"]
            assert any(
                i["unique"] and i["columns"] == ["code"] for i in table["indexes"]
            )
            assert table["foreign"] == [
                {"columns": ["parent_id"], "table": parent, "references": ["id"]}
            ]
            assert any(i["columns"] == ["parent_id"] for i in table["indexes"])
            assert capabilities(dialect)["profile"] == (dialect == "postgres")
    finally:
        with engine.begin() as conn:
            conn.exec_driver_sql(f"DROP TABLE {child}")
            conn.exec_driver_sql(f"DROP TABLE {parent}")
        engine.dispose()


def test_verified_question_lifecycle(client, app):
    import sqlite3

    from sqlalchemy import select

    from querypilot.store import Verification

    c, base = client
    version = c.get(base + "/schema").json()["version"]
    payload = {
        "verify": True,
        "question": "Who spends the most?",
        "name": "Ranking",
        "sql": STARTER,
        "schema_version": version,
    }
    for override in (
        {"question": " "},
        {"sql": "DELETE FROM orders"},
        {"schema_version": "outdated"},
    ):
        assert c.post(base + "/save", json={**payload, **override}).status_code == 422
    assert c.post(base + "/save", json=payload).is_success
    assert c.post(base + "/save", json={**payload, "verify": False}).is_success
    with app.state.store.session() as db:
        entry = db.scalar(select(Verification))
        assert entry.owner == c.get("/api/me").json()["id"]
        assert payload["question"] not in entry.question
    versions = c.get(base + "/activity").json()["saved"]
    assert versions[0]["verification"] is None
    assert versions[1]["verification"] == "verified"
    assert versions[1]["question"] == payload["question"]
    with sqlite3.connect(app.state.store.demo) as conn:
        conn.execute("CREATE INDEX changed ON orders(total)")
    assert c.get(base + "/activity").json()["saved"][1]["verification"] == "stale"
    assert c.post(base + "/save", json=payload).status_code == 422
    sign(c)
    assert c.get(base + "/activity").status_code == 404


def test_generation_analysis_and_clarification_never_dispatch(client, monkeypatch):
    import querypilot.main as main

    c, base = client

    def fail(*args, **kwargs):
        pytest.fail("unexpected execution or model request")

    monkeypatch.setattr(main, "execute", fail)
    monkeypatch.setattr(httpx, "post", fail)

    def ask(prompt):
        return c.post(
            base + "/query", json={"action": "generate", "prompt": prompt}
        ).json()

    options = ask("monthly revenue")
    assert "sql" not in options
    assert "paid_at" in ask(options["choices"][1])["sql"]
    assert "created_at" in ask(options["choices"][0])["sql"]
    assert "ORDER BY orders" in ask(ask("top 5 customers")["choices"][1])["sql"]
    assert "sql" not in ask("monthly revenue except refunds")
    for sql in (STARTER, "SELECT missing FROM orders", "SELECT * FROM orders WHERE"):
        assert c.post(
            base + "/query", json={"action": "analyze", "sql": sql}
        ).status_code in (200, 422)


@pytest.mark.parametrize(
    ("sql", "warning"),
    [
        (
            "SELECT SUM(o.total) FROM orders o JOIN order_items i ON o.id=i.order_id",
            "double-counting",
        ),
        (
            "SELECT SUM(o.total) FROM order_items i JOIN orders o ON i.order_id=o.id",
            "double-counting",
        ),
        (
            "SELECT o.total FROM orders o JOIN customers c ON o.id=c.id",
            "o.customer_id = c.id",
        ),
        ("SELECT o.id FROM orders o JOIN customers c ON c.id=c.id", "Cartesian"),
        (
            "SELECT SUM(o.total) FROM orders o JOIN customers c ON o.customer_id=c.id",
            None,
        ),
        (
            "SELECT COUNT(DISTINCT o.id) FROM orders o JOIN order_items i ON i.order_id=o.id",
            None,
        ),
    ],
)
def test_join_diagnostics(client, sql, warning):
    c, base = client
    response = c.post(base + "/query", json={"action": "analyze", "sql": sql})
    assert response.is_success, response.text
    advice = " ".join(response.json()["advice"])
    if warning:
        assert warning in advice
    else:
        assert "double-counting" not in advice and "differs from" not in advice


def test_remote_draft_failures(app, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-fixture")
    with TestClient(app, headers={"X-QueryPilot": "1"}) as c:
        base = sign(c, "register")
        body = {
            "action": "generate",
            "prompt": "show order totals",
            "scope": ["orders", "order_items"],
            "remote": True,
        }
        body["preview_id"] = c.post(base + "/preview", json=body).json()["preview_id"]

        def mock(url, **kw):
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [{"type": "output_text", "text": raw}],
                        }
                    ],
                },
            )

        monkeypatch.setattr(httpx, "post", mock)
        for invalid in [
            "bad json",
            json.dumps({"sql": "SELECT * FROM missing", "explanation": "Bad table"}),
            json.dumps(
                {
                    "sql": "SELECT SUM(o.total) FROM orders o JOIN order_items i ON o.id=i.order_id",
                    "explanation": "Incorrect total",
                }
            ),
        ]:
            raw = invalid
            assert c.post(base + "/query", json=body).status_code == 422
        raw = json.dumps({"sql": "", "explanation": "Which date?"})
        assert (
            c.post(base + "/query", json=body).json()["clarification"] == "Which date?"
        )


def test_correction_targets_identifier_not_literal(client):
    c, base = client
    sql = "SELECT 'nme',\n  nme FROM customers"
    detail = c.post(base + "/query", json={"sql": sql, "action": "analyze"}).json()[
        "detail"
    ]
    assert (detail["line"], detail["column"]) == (2, 3)
    assert detail["suggestion"] == "SELECT 'nme',\n  name FROM customers"
