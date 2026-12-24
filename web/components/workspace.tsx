import { Connection } from "./catalog";
import { useEffect, useState } from "react";
import {
  PanelLeft,
  LayoutDashboard,
  SquareTerminal,
  History,
  Bookmark,
  Database,
  Lock,
  Sun,
  Moon,
  Play,
  Plus,
  FileCode2,
  X,
  Sparkles,
  AlignLeft,
  Settings2,
  ChevronDown,
} from "lucide-react";
import {
  Activity,
  Analysis,
  Config,
  Detail,
  Draft,
  Result,
  Review,
  Schema,
  Table,
  User,
  api,
  detail,
  dialect,
  review,
  submit,
} from "./types";
import { Logo, Explorer, Relations, Modal, Loading } from "./common";
import { Reports, Page, Comparison } from "./reports";
import Editor from "./editor";
import { Assistant } from "./assistant";
import { Results, Panel } from "./results";

type Props = {
  user: User;
  setUser: (u: User) => void;
  config: Config;
  dark: boolean;
  toggle: () => void;
  logout: () => Promise<void>;
};
type Tab = {
  question?: string;
  name: string;
  sql: string;
  result?: Result;
  plan?: Result["plan"];
  snapshot?: boolean;
  error?: Detail;
};
const nav = {
  Dashboard: LayoutDashboard,
  "SQL editor": SquareTerminal,
  "Query history": History,
  "Saved queries": Bookmark,
};
export default function Workspace(props: Props) {
  const [ids, change] = useState(["", ""]);
  const space =
    props.user.spaces.find((s) => s.id === ids[0]) || props.user.spaces[0];
  const target = space.targets.find((t) => t.id === ids[1]) || space.targets[0];
  return (
    <Desk
      key={target.id}
      {...props}
      wid={space.id}
      tid={target.id}
      switchTo={(w, t) => change([w, t])}
    />
  );
}
function Desk({
  user,
  setUser,
  config,
  dark,
  toggle,
  logout,
  wid,
  tid,
  switchTo,
}: Props & {
  wid: string;
  tid: string;
  switchTo: (w: string, t: string) => void;
}) {
  const space = user.spaces.find((s) => s.id === wid)!;
  const target = space.targets.find((t) => t.id === tid)!;
  const path = "w/" + wid + "/" + tid;
  const [data, setData] = useState<Schema>({ tables: [], starter: null });
  const [tabs, setTabs] = useState<Tab[]>([{ name: "Untitled", sql: "" }]);
  const [idx, pick] = useState(0);
  const tab = tabs[idx];
  const [page, go] = useState<Page>("SQL editor");
  const [panel, select] = useState<Panel>("Results");
  const [side, sidebar] = useState(window.innerWidth > 850);
  const [ai, assistant] = useState(window.innerWidth > 1050);
  const [large, expand] = useState(false);
  const [modal, show] = useState("");
  const [alternative, compareTo] = useState("");
  const [activity, logs] = useState<Activity>({ events: [], saved: [] });
  const [busy, wait] = useState(false);
  const [msg, notify] = useState("");
  const [ticket, stage] = useState<Review>();
  const [question, ask] = useState("");
  const [verify, mark] = useState(false);
  const [name, rename] = useState("");
  const [failure, fail] = useState("");
  function close() {
    show("");
    fail("");
  }
  function patch(v: Partial<Tab>) {
    setTabs((prev) => prev.map((t, i) => (i === idx ? { ...t, ...v } : t)));
  }
  function open(sql = "", name = "Untitled", question = "") {
    setTabs([...tabs, { name, sql, question }]);
    pick(tabs.length);
    go("SQL editor");
    select("Results");
    expand(false);
    close();
    if (window.innerWidth < 1050) {
      sidebar(false);
      assistant(false);
    }
  }
  function preview(t: Table) {
    const q = target.dialect === "mysql" ? "`" : '"';
    open(
      "SELECT * FROM " + q + t.name.replaceAll(q, q + q) + q + " LIMIT 25;",
      t.name,
    );
  }
  function compare(sql: string) {
    compareTo(sql);
    show("compare");
  }
  function save() {
    rename(tab.name);
    ask(tab.question || "");
    mark(false);
    show("Save query");
  }
  async function load(first = false) {
    wait(true);
    try {
      const s = await api<Schema>(path + "/schema");
      if (data.version && data.version !== s.version) {
        setTabs((prev) => prev.map((t) => ({ name: t.name, sql: t.sql })));
        select("Results");
        stage(undefined);
      }
      setData(s);
      if (s.changes && Object.values(s.changes).some((a) => a.length))
        show("Schema changes");
      else if (!first) notify("Schema refreshed · No changes");
      if (first && s.starter)
        setTabs([{ ...s.starter, snapshot: true, name: "Top customers" }]);
    } catch (e) {
      notify(detail(e).message);
    } finally {
      wait(false);
    }
  }
  const refresh = () =>
    api<Activity>(path + "/activity")
      .then(logs)
      .catch((e) => notify(detail(e).message));
  useEffect(() => {
    void load(true);
  }, []);
  useEffect(() => {
    if (page !== "SQL editor") void refresh();
  }, [page]);
  useEffect(() => {
    if (msg) {
      const id = setTimeout(() => notify(""), 3500);
      return () => clearTimeout(id);
    }
  }, [msg]);
  function change(sql: string) {
    patch({
      sql,
      result: undefined,
      plan: undefined,
      snapshot: false,
      error: undefined,
    });
    select("Results");
  }
  async function analyze() {
    try {
      return await api<Analysis>(path + "/query", {
        action: "analyze",
        sql: tab.sql,
      });
    } catch (e) {
      patch({ error: detail(e) });
      throw e;
    }
  }
  async function request(action: string) {
    if (busy) return;
    wait(true);
    try {
      const r = await review(path, tab.sql, action);
      stage(r);
      show("Review statement");
    } catch (e) {
      patch({ error: detail(e) });
      select("Results");
    } finally {
      wait(false);
    }
  }
  async function approve() {
    if (!ticket || busy) return;
    wait(true);
    try {
      const result = await submit(path, ticket);
      if (ticket.action === "run") {
        patch({ result, snapshot: false, error: undefined });
        select("Results");
      } else {
        patch({ plan: result.plan, error: undefined });
        select("Execution plan");
      }
    } catch (e) {
      patch({ error: detail(e) });
    } finally {
      close();
      stage(undefined);
      wait(false);
    }
  }
  async function persist() {
    wait(true);
    try {
      if (modal === "Save query") {
        await api(path + "/save", {
          sql: tab.sql,
          name,
          verify,
          question: verify ? question : "",
          schema_version: data.version,
        });
        patch({ name });
        notify("Version saved");
      } else {
        const res = await api<{ id: string }>("workspaces", { name });
        setUser(await api<User>("me"));
        switchTo(res.id, "");
      }
      close();
    } catch (e) {
      fail(detail(e).message);
    } finally {
      wait(false);
    }
  }
  async function attach(id: string) {
    try {
      const row = await api<{ id: string }>("w/" + wid + "/attach/" + id, {});
      setUser(await api<User>("me"));
      switchTo(wid, row.id);
    } catch (e) {
      fail(detail(e).message);
    }
  }
  return (
    <div className="shell">
      {side && (
        <>
          <button
            className="veil"
            aria-label="Close sidebar"
            onClick={() => sidebar(false)}
          />
          <aside className="side">
            <Logo />
            <button className="space row" onClick={() => show("Workspaces")}>
              <span className="tile">{space.name[0]}</span>
              <span className="truncate">{space.name}</span>
              <ChevronDown className="ml-auto" />
            </button>
            <nav>
              {(Object.keys(nav) as Page[]).map((p) => {
                const Icon = nav[p];
                return (
                  <button
                    key={p}
                    className={p === page ? "active" : ""}
                    onClick={() => {
                      go(p);
                      if (window.innerWidth < 851) sidebar(false);
                    }}
                  >
                    <Icon />
                    {p}
                  </button>
                );
              })}
            </nav>
            <Explorer
              tables={data.tables}
              loading={busy}
              refresh={() => load()}
              openMap={() => show("Schema relationships")}
              preview={preview}
            />
            <button className="account row" onClick={() => show("Account")}>
              <span className="tile">
                {user.email?.[0].toUpperCase() || "D"}
              </span>
              <span className="truncate">{user.email || "Demo account"}</span>
              <Settings2 className="ml-auto" />
            </button>
          </aside>
        </>
      )}
      <div className="main">
        <header className="top row">
          <button
            title="Toggle sidebar"
            className="icon"
            onClick={() => sidebar(!side)}
          >
            <PanelLeft />
          </button>
          <strong>{page}</strong>
          <button className="row db ml-auto" onClick={() => show("Databases")}>
            <Database />
            {target.name}
            <ChevronDown />
          </button>
          <span className="row readonly">
            <Lock />
            Read only
          </span>
          <button className="icon" onClick={toggle} title="Switch theme">
            {dark ? <Sun /> : <Moon />}
          </button>
          {page === "SQL editor" && (
            <button
              className={"row pilot " + (ai ? "active" : "")}
              onClick={() => assistant(!ai)}
            >
              <Sparkles />
              Pilot AI
            </button>
          )}
        </header>
        {page !== "SQL editor" ? (
          <Reports
            {...{ page, activity, open, compare, refresh, space, target }}
            connections={() => show("Databases")}
          />
        ) : (
          <div className="body">
            <main className={"work " + (large ? "large" : "")}>
              <div className="tabs row">
                {tabs.map((t, i) => (
                  <div
                    key={i}
                    className={"row " + (i === idx ? "current" : "")}
                  >
                    <button
                      className="row"
                      onClick={() => {
                        pick(i);
                        select("Results");
                      }}
                    >
                      <FileCode2 />
                      {t.name}
                    </button>
                    {tabs.length > 1 && (
                      <button
                        title="Close tab"
                        className="icon"
                        onClick={() => {
                          if (
                            t.sql &&
                            !confirm(
                              "Close this tab? Unsaved edits will be lost.",
                            )
                          )
                            return;
                          setTabs(tabs.filter((_, j) => i !== j));
                          pick(Math.max(0, idx - (i <= idx ? 1 : 0)));
                        }}
                      >
                        <X />
                      </button>
                    )}
                  </div>
                ))}
                <button
                  title="New query"
                  className="icon"
                  onClick={() => open()}
                >
                  <Plus />
                </button>
              </div>
              <div className="tools row">
                <button
                  className="primary"
                  disabled={busy || !tab.sql.trim()}
                  onClick={() => request("run")}
                >
                  <Play fill="currentColor" />
                  Run query <kbd>Ctrl ↵</kbd>
                </button>
                <button
                  disabled={busy}
                  onClick={() =>
                    analyze()
                      .then((a) => change(a.formatted))
                      .catch(() => {})
                  }
                >
                  <AlignLeft />
                  Format
                </button>
                <button disabled={!tab.sql.trim()} onClick={save}>
                  <Bookmark />
                  Save
                </button>
                <small className="ml-auto">{dialect[target.dialect]}</small>
              </div>
              <Editor
                key={idx}
                value={tab.sql}
                change={change}
                run={() => request("run")}
                save={save}
                tables={data.tables}
                dialect={target.dialect}
                error={tab.error}
              />
              <Results
                key={idx + tab.sql}
                {...tab}
                panel={panel}
                select={(p) => {
                  select(p);
                  if (p === "Execution plan" && !tab.plan) request("plan");
                }}
                profile={
                  target.capabilities.profile
                    ? () => request("profile")
                    : undefined
                }
                large={large}
                expand={() => expand(!large)}
                notify={notify}
                apply={(sql) => open(sql, "Correction")}
              />
            </main>
            {ai && (
              <Assistant
                key={idx + tab.sql}
                hide={() => assistant(false)}
                tables={data.tables}
                model={config.model && !!user.email}
                analyze={analyze}
                path={path}
                generate={(prompt, remote, scope, preview_id) =>
                  api<Draft>(path + "/query", {
                    action: "generate",
                    prompt,
                    remote,
                    scope,
                    preview_id,
                  })
                }
                insert={(sql, question) => open(sql, "SQL draft", question)}
                compare={compare}
                sample={!target.source}
              />
            )}
          </div>
        )}
      </div>
      {busy && !modal && (
        <div className="blocking">
          <Loading />
        </div>
      )}
      {msg && (
        <div role="status" className="notice">
          {msg}
        </div>
      )}
      {modal === "compare" ? (
        <Comparison
          left={tab.sql}
          right={alternative}
          path={path}
          close={close}
          insert={(s) => open(s, "Alternative")}
        />
      ) : (
        modal && (
          <Modal
            title={modal}
            close={() => {
              if (!busy) close();
            }}
            wide={modal === "Schema relationships"}
          >
            {modal === "Schema changes" && (
              <>
                <p>
                  The catalog changed since its last refresh. Review any
                  affected queries before running them.
                </p>
                {Object.entries(data.changes || {}).map(
                  ([key, items]) =>
                    items.length > 0 && (
                      <div className="record" key={key}>
                        <b>{key}</b>
                        {items.join(", ")}
                      </div>
                    ),
                )}
                <button
                  className="secondary"
                  onClick={() => show("Schema relationships")}
                >
                  Inspect relationships
                </button>
              </>
            )}
            {modal === "Schema relationships" && (
              <Relations tables={data.tables} preview={preview} />
            )}
            {modal === "Review statement" && ticket && (
              <>
                <b>
                  {target.name} · {ticket.action}
                </b>
                <pre>{ticket.effective}</pre>
                <p>
                  {ticket.action === "profile"
                    ? "EXPLAIN ANALYZE executes this query. "
                    : ""}
                  Read only · 5 s query budget · 200 displayed rows. An extra
                  row checks for truncation. Review expires after two minutes.
                </p>
                <button className="primary" disabled={busy} onClick={approve}>
                  {busy ? "Working…" : "Approve " + ticket.action}
                </button>
              </>
            )}
            {modal === "Account" && (
              <>
                <p>
                  {user.email ||
                    "Temporary demo session. Sign out to create a persistent account."}
                </p>
                <pre>{user.id}</pre>
                <button
                  className="secondary"
                  onClick={() => logout().catch((e) => fail(detail(e).message))}
                >
                  Sign out
                </button>
              </>
            )}
            {modal === "Workspaces" && (
              <>
                {user.spaces.map((w) => (
                  <button
                    className="record"
                    key={w.id}
                    onClick={() => {
                      switchTo(w.id, "");
                      close();
                    }}
                  >
                    {w.name}
                  </button>
                ))}
                <button
                  className="primary mt-3"
                  onClick={() => {
                    rename("");
                    show("Create workspace");
                  }}
                >
                  New workspace
                </button>
              </>
            )}
            {modal === "Databases" && (
              <>
                {space.targets.map((t) => (
                  <Connection
                    key={t.id}
                    target={t}
                    wid={wid}
                    choose={() => {
                      switchTo(wid, t.id);
                      close();
                    }}
                    revoked={async () => {
                      setUser(await api<User>("me"));
                      close();
                    }}
                  />
                ))}
                <p>
                  Additional databases must be provisioned by your
                  administrator.
                </p>
                {user.sources
                  .filter((s) => !space.targets.some((t) => t.source === s.id))
                  .map((s) => (
                    <button
                      key={s.id}
                      className="secondary"
                      onClick={() => attach(s.id)}
                    >
                      Connect {s.name}
                    </button>
                  ))}
              </>
            )}
            {["Save query", "Create workspace"].includes(modal) && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  persist();
                }}
              >
                <input
                  className="input w-full"
                  aria-label="Name"
                  value={name}
                  required
                  maxLength={64}
                  onChange={(e) => rename(e.target.value)}
                />
                {modal === "Save query" && (
                  <>
                    <label className="row gap-2 mt-4">
                      <input
                        type="checkbox"
                        checked={verify}
                        onChange={(e) => mark(e.target.checked)}
                      />
                      I checked this SQL and its answer. Mark this version
                      verified.
                    </label>
                    {verify && (
                      <input
                        className="input mt-3 w-full"
                        aria-label="Business question"
                        placeholder="What question does this SQL answer?"
                        value={question}
                        required
                        maxLength={1500}
                        onChange={(e) => ask(e.target.value)}
                      />
                    )}
                    <p>
                      This saves the full SQL, including literals. Remove
                      sensitive values first.
                    </p>
                  </>
                )}
                <button
                  className="primary mt-3"
                  disabled={busy || !name.trim()}
                >
                  Save
                </button>
              </form>
            )}
            {failure && <p className="red">{failure}</p>}
          </Modal>
        )
      )}
    </div>
  );
}
