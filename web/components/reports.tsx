import { useState } from "react";
import {
  BarChart3,
  Database,
  Clock3,
  TriangleAlert,
  History,
  Bookmark,
  Play,
  ArrowRight,
  GitCompare,
  RefreshCw,
} from "lucide-react";
import {
  Activity,
  Result,
  Review,
  review,
  submit,
  Target,
  Space,
  api,
  time,
  detail,
  dialect,
} from "./types";
import { Plan } from "./results";
import { Modal } from "./common";

export type Page =
  "SQL editor" | "Dashboard" | "Query history" | "Saved queries";
type Props = {
  page: Page;
  activity: Activity;
  open: (sql: string, name?: string, question?: string) => void;
  compare: (v: string) => void;
  refresh: () => void;
  space: Space;
  target: Target;
  connections: () => void;
};
const date = (ts: number) => new Date(ts * 1000).toLocaleString();
export function Reports({
  page,
  activity,
  open,
  compare,
  refresh,
  space,
  target,
  connections,
}: Props) {
  const [audit, toggle] = useState(false);
  const [filter, set] = useState("");
  const runs = activity.events.filter(
    (e) => e.action === "run" && e.status === "ok",
  );
  const slow = runs.filter((e) => e.duration! >= 500);
  const mean = runs.length
    ? time(runs.reduce((a, v) => a + v.duration!, 0) / runs.length)
    : "—";
  const recent = runs.slice(0, 32).reverse();
  const max = Math.max(...recent.map((r) => r.duration!), 0.01);
  const freq = new Map<string, number>();
  for (const r of runs)
    if (r.fingerprint)
      freq.set(r.fingerprint, 1 + (freq.get(r.fingerprint) ?? 0));
  const top = [...freq].sort((a, b) => b[1] - a[1])[0];
  const home = page === "Dashboard";
  const saved = page === "Saved queries";
  const events = (
    home
      ? runs.slice(0, 5)
      : activity.events.filter(
          (e) => audit || e.action === "run" || e.action === "profile",
        )
  ).filter((e) =>
    (e.fingerprint || e.action).toLowerCase().includes(filter.toLowerCase()),
  );
  const versions = activity.saved.filter((e) =>
    (e.name + e.sql + (e.question || ""))
      .toLowerCase()
      .includes(filter.toLowerCase()),
  );
  return (
    <main className="report scroll">
      <div className="reportInner">
        <div className="row gap-2">
          <h1>{page}</h1>
          <button
            className="icon ml-auto"
            onClick={refresh}
            title="Refresh activity"
          >
            <RefreshCw />
          </button>
        </div>
        <p>
          {target.name} · {dialect[target.dialect]} ·{" "}
          {saved
            ? "Latest 200 versions"
            : "Based on the latest 200 database events"}
        </p>
        {home ? (
          <>
            <div className="stats">
              {[
                [Database, "Databases", space.targets.length],
                [BarChart3, "Successful runs", runs.length],
                [Clock3, "Average time", mean],
                [TriangleAlert, "Slow ≥ 500 ms", slow.length],
              ].map(([Icon, label, value]: any, i) => (
                <div key={label}>
                  <Icon />
                  {label}
                  <b>{value}</b>
                  {!i && (
                    <button onClick={connections}>
                      Manage <ArrowRight />
                    </button>
                  )}
                </div>
              ))}
            </div>
            <h3>Execution time</h3>
            {recent.length ? (
              <>
                <div className="trend">
                  {recent.map((r, i) => (
                    <button
                      key={r.id}
                      disabled
                      title={date(r.at) + " · " + time(r.duration!)}
                      style={{ height: 5 + (95 * r.duration!) / max + "%" }}
                    >
                      <span>
                        {i === recent.length - 1
                          ? "Latest"
                          : i === 0
                            ? "First"
                            : ""}
                      </span>
                    </button>
                  ))}
                </div>
                <p>
                  Peak {time(max)} · SQL text is kept only in saved queries.
                </p>
              </>
            ) : (
              <div className="empty">
                Run a query in the editor to start tracking performance.
              </div>
            )}
            {top && (
              <>
                <h3>Most frequent statement ID</h3>
                <button className="record" disabled>
                  <pre>{top[0]}</pre>
                  <b>{top[1]} runs</b>
                </button>
              </>
            )}
            {slow.length > 0 && (
              <>
                <h3>Slow queries</h3>
                {slow.slice(0, 5).map((e) => (
                  <button className="record" key={e.id} disabled>
                    <pre>{date(e.at)}</pre>
                    <b className="red">{time(e.duration!)}</b>
                  </button>
                ))}
              </>
            )}
            <h3>Recent queries</h3>
          </>
        ) : (
          <div className="row gap-3 my-5 wrap">
            <input
              className="input grow"
              placeholder="Filter by name or statement ID…"
              value={filter}
              onChange={(e) => set(e.target.value)}
            />
            {!saved && (
              <button className="secondary" onClick={() => toggle(!audit)}>
                {audit ? "Show runs" : "View audit log"}
              </button>
            )}
          </div>
        )}
        {saved ? (
          <>
            {!versions.length && (
              <div className="empty">
                No saved versions match. Save SQL from the editor to create a
                version.
              </div>
            )}
            {versions.map((v) => (
              <div className="version" key={v.id}>
                <div className="row gap-2">
                  <Bookmark />
                  {v.name}
                  <small className="ml-auto">
                    v
                    {
                      activity.saved.filter(
                        (s) => s.name === v.name && s.id <= v.id,
                      ).length
                    }{" "}
                    · {date(v.at)}
                  </small>
                </div>
                {v.verification && (
                  <>
                    <p
                      className={
                        v.verification === "verified" ? "green" : "red"
                      }
                    >
                      {v.verification === "verified"
                        ? "Owner verified · Current schema"
                        : v.verification === "stale"
                          ? "Schema changed · Verify again"
                          : "Schema unavailable · Verification unchecked"}
                    </p>
                    <strong>{v.question}</strong>
                  </>
                )}
                <pre>{v.sql}</pre>
                {v.notes && <p>{v.notes}</p>}
                <div className="row gap-2">
                  <button
                    className="secondary"
                    onClick={() => open(v.sql, v.name, v.question)}
                  >
                    Open in editor
                  </button>
                  <button className="secondary" onClick={() => compare(v.sql)}>
                    <GitCompare />
                    Compare with editor
                  </button>
                </div>
              </div>
            ))}
          </>
        ) : (
          <>
            {!events.length && (
              <div className="empty">No matching activity yet.</div>
            )}
            {events.map((e) => (
              <button key={e.id} disabled className="record">
                <History />
                <div className="min-w-0">
                  <pre>{e.fingerprint || e.action}</pre>
                  <small>
                    {date(e.at)} · {e.action} · {e.status}
                    {e.rows != null ? " · " + e.rows + " rows" : ""}
                  </small>
                </div>
                {e.duration != null && (
                  <b className="ml-auto">{time(e.duration)}</b>
                )}
              </button>
            ))}
          </>
        )}
      </div>
    </main>
  );
}
type Pair = { run: Result; plan: Result };
export function Comparison({
  left,
  right,
  path,
  close,
  insert,
}: {
  left: string;
  right: string;
  path: string;
  close: () => void;
  insert: (v: string) => void;
}) {
  const [reviews, stage] = useState<Review[]>([]);
  const [pairs, set] = useState<Pair[]>([]);
  const [busy, wait] = useState(false);
  const [err, error] = useState("");
  async function run() {
    wait(true);
    error("");
    set([]);
    try {
      const output: Pair[] = [];
      if (!reviews.length) {
        const entries = await Promise.all(
          [left, right].flatMap((sql) =>
            ["plan", "run"].map((a) => review(path, sql, a)),
          ),
        );
        stage(entries);
        return;
      }
      stage([]);
      for (const i of [0, 2]) {
        output.push({
          plan: await submit(path, reviews[i]),
          run: await submit(path, reviews[i + 1]),
        });
      }
      set(output);
    } catch (e) {
      error(detail(e).message);
    } finally {
      wait(false);
    }
  }
  const complete = pairs.length === 2;
  return (
    <Modal title="Compare queries" wide close={close}>
      <p>
        Review both statements. Compare runs each query once and requests both
        plans. Timings can vary with cache state and load.
      </p>
      <div className="pair">
        {[left, right].map((sql, i) => (
          <section key={i}>
            <h3>{i ? "Alternative" : "Current editor"}</h3>
            <pre>
              {reviews.length
                ? reviews
                    .slice(i * 2, i * 2 + 2)
                    .map((r) => r.effective)
                    .join("\n\n")
                : sql || "Empty statement"}
            </pre>
            {pairs[i] && (
              <>
                <b>
                  {time(pairs[i].run.duration)} · {pairs[i].run.rows.length}{" "}
                  rows
                </b>
                <Plan nodes={pairs[i].plan.plan} />
              </>
            )}
          </section>
        ))}
      </div>
      {err && <p className="red">{err}</p>}
      {complete && (
        <p>
          {pairs.some((p) => p.run.truncated)
            ? "Results capped. Full comparison unavailable."
            : JSON.stringify(pairs[0].run.rows) ===
                  JSON.stringify(pairs[1].run.rows) &&
                JSON.stringify(pairs[0].run.columns) ===
                  JSON.stringify(pairs[1].run.columns)
              ? "Returned columns and ordered values match in this sample."
              : "Returned columns, values or row order differ."}
        </p>
      )}
      <div className="row gap-2 mt-4 wrap">
        <button
          className="primary"
          disabled={busy || !left.trim()}
          onClick={run}
        >
          <Play />
          {busy
            ? "Working…"
            : reviews.length
              ? "Approve all four statements"
              : "Review comparison"}
        </button>
        <button className="secondary" onClick={() => insert(right)}>
          Open alternative in new tab
        </button>
      </div>
    </Modal>
  );
}
