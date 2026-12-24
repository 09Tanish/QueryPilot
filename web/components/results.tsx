import { useState } from "react";
import {
  ArrowDownUp,
  ArrowDown,
  ArrowUp,
  ChartColumn,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Copy,
  Download,
  GitFork,
  Maximize2,
  Minimize2,
  Table2,
  TriangleAlert,
  Workflow,
} from "lucide-react";
import { Result, Node, Detail, time } from "./types";

export function Plan({ nodes }: { nodes: Node[] }) {
  return (
    <div className="plan">
      {nodes.map((n, i) => (
        <div
          key={i}
          className={"node " + (n.warning ? "warn" : "")}
          style={{ marginLeft: Math.min(n.depth, 8) * 14 }}
        >
          {n.warning ? <TriangleAlert /> : <GitFork />}
          <div>
            {n.label}
            <div className="nodeMeta">
              {[
                n.cost != null ? "Cost " + n.cost : null,
                n.rows != null ? "Est. rows " + n.rows : null,
                n.ms != null ? time(n.ms) : null,
              ]
                .filter(Boolean)
                .join(" · ")}
            </div>
          </div>
        </div>
      ))}
      {nodes.some((n) => n.warning) && (
        <p>
          Check highlighted scans and sorts against the table size and
          selectivity. Small tables can be faster to scan.
        </p>
      )}
    </div>
  );
}
function csv(result: Result) {
  return [result.columns, ...result.rows]
    .map((row) =>
      row
        .map((v) => {
          const value = String(v ?? "");
          const text =
            typeof v === "string" && /^[\s]*[=+@-]/.test(value)
              ? "'" + value
              : value;
          return '"' + text.replaceAll('"', '""') + '"';
        })
        .join(","),
    )
    .join("\r\n");
}
function Grid({ result }: { result: Result }) {
  const [sort, setSort] = useState({ key: -1, dir: 1 });
  const [page, setPage] = useState(0);
  const rows =
    sort.key < 0
      ? result.rows
      : [...result.rows].sort(
          (a, b) =>
            String(a[sort.key]).localeCompare(String(b[sort.key]), undefined, {
              numeric: true,
            }) * sort.dir,
        );
  const size = 25;
  return (
    <>
      <div className="gridScroll scroll">
        <table>
          <thead>
            <tr>
              <th>#</th>
              {result.columns.map((s, i) => {
                const Arrow =
                  i === sort.key
                    ? sort.dir === 1
                      ? ArrowUp
                      : ArrowDown
                    : ArrowDownUp;
                return (
                  <th key={i}>
                    <button
                      className="row"
                      onClick={() => {
                        setSort({
                          key: i,
                          dir: i === sort.key ? -sort.dir : 1,
                        });
                        setPage(0);
                      }}
                    >
                      {s}
                      <Arrow />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.slice(page * size, page * size + size).map((row, i) => (
              <tr key={i}>
                <td>{page * size + i + 1}</td>
                {row.map((v, j) => (
                  <td key={j} title={String(v)}>
                    {v === null ? (
                      <em>NULL</em>
                    ) : typeof v === "number" &&
                      /revenue|total|amount|price/i.test(result.columns[j]) ? (
                      v.toLocaleString("en-US", {
                        minimumFractionDigits: 2,
                        maximumFractionDigits: 8,
                      })
                    ) : (
                      String(v)
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && (
          <div className="blank">The query returned no rows.</div>
        )}
      </div>
      {rows.length > size && (
        <div className="row pager">
          <button
            className="icon"
            disabled={!page}
            onClick={() => setPage(page - 1)}
          >
            <ChevronLeft />
          </button>
          Page {page + 1} / {Math.ceil(rows.length / size)}
          <button
            className="icon"
            disabled={(page + 1) * size >= rows.length}
            onClick={() => setPage(page + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </>
  );
}
function Chart({ result }: { result: Result }) {
  const numeric = result.columns
    .map((_, i) => i)
    .filter((i) => result.rows.some((r) => typeof r[i] === "number"));
  const [metric, setMetric] = useState(numeric.at(-1));
  const [label, setLabel] = useState(0);
  if (metric === undefined)
    return (
      <div className="blank">
        Select a numeric column in your SQL to plot a chart.
      </div>
    );
  const top = result.rows.slice(0, 30);
  const max = Math.max(
    ...top.map((r) => Math.abs(Number(r[metric]) || 0)),
    0.001,
  );
  return (
    <div className="plot scroll">
      <div className="row gap-3 wrap">
        Label
        <select
          aria-label="Label"
          value={label}
          onChange={(e) => setLabel(+e.target.value)}
        >
          {result.columns.map((c, i) => (
            <option key={i} value={i}>
              {c}
            </option>
          ))}
        </select>
        Value
        <select
          aria-label="Value"
          value={metric}
          onChange={(e) => setMetric(+e.target.value)}
        >
          {numeric.map((i) => (
            <option key={i} value={i}>
              {result.columns[i]}
            </option>
          ))}
        </select>
      </div>
      {top.map((row, i) => (
        <div className="bar" key={i}>
          <span className="truncate">{String(row[label])}</span>
          <i
            style={{
              width: (Math.abs(Number(row[metric]) || 0) / max) * 100 + "%",
              background: Number(row[metric]) < 0 ? "var(--red)" : undefined,
            }}
          />
          <b>{String(row[metric])}</b>
        </div>
      ))}
      {result.rows.length > 30 && <p>Showing the first 30 rows.</p>}
    </div>
  );
}
export type Panel = "Results" | "Execution plan" | "Chart";
type Props = {
  result?: Result;
  plan?: Node[];
  snapshot?: boolean;
  panel: Panel;
  select: (p: Panel) => void;
  expand: () => void;
  large: boolean;
  profile?: () => void;
  notify: (v: string) => void;
  error?: Detail;
  apply: (s: string) => void;
};
export function Results({
  result,
  plan,
  panel,
  select,
  large,
  expand,
  profile,
  notify,
  error,
  apply,
  snapshot,
}: Props) {
  function download(r: Result) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv(r)], { type: "text/csv" }));
    a.download = "query-results.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <section className="results">
      <div className="row resultNav">
        {(["Results", "Execution plan", "Chart"] as Panel[]).map((p) => {
          const Icon =
            p === "Results" ? Table2 : p === "Chart" ? ChartColumn : Workflow;
          return (
            <button
              key={p}
              className={"row " + (panel === p ? "chosen" : "")}
              onClick={() => select(p)}
            >
              <Icon />
              {p}
              {p === "Results" && result && (
                <span className="count">{result.rows.length}</span>
              )}
            </button>
          );
        })}
        <div className="row ml-auto">
          {result && panel !== "Execution plan" && (
            <>
              <button
                title="Copy results as CSV"
                className="icon"
                onClick={() =>
                  navigator.clipboard
                    .writeText(csv(result))
                    .then(() => notify("Copied results"))
                    .catch(() => notify("Clipboard access unavailable"))
                }
              >
                <Copy />
              </button>
              <button
                title="Download CSV"
                className="icon"
                onClick={() => download(result)}
              >
                <Download />
              </button>
            </>
          )}
          <button
            className="icon"
            title={large ? "Restore editor" : "Expand results"}
            onClick={expand}
          >
            {large ? <Minimize2 /> : <Maximize2 />}
          </button>
        </div>
      </div>
      {error ? (
        <div className="errorBox scroll">
          <strong>
            {error.line
              ? "Line " + error.line + ", column " + error.column
              : "Unable to complete query"}
          </strong>
          <p>{error.message}</p>
          {error.suggestion && (
            <button
              onClick={() => apply(error.suggestion!)}
              className="secondary mt-3"
            >
              Review correction
            </button>
          )}
        </div>
      ) : panel === "Execution plan" ? (
        <div className="scroll">
          {profile && (
            <button className="secondary m-3" onClick={profile}>
              Run EXPLAIN ANALYZE
            </button>
          )}
          {plan ? (
            <Plan nodes={plan} />
          ) : (
            <div className="blank">
              Request an execution plan for this query.
            </div>
          )}
        </div>
      ) : !result ? (
        <div className="blank">
          <Table2 />
          Run the query to see {panel === "Chart" ? "a chart" : "results"}.
        </div>
      ) : panel === "Chart" ? (
        <Chart result={result} />
      ) : (
        <Grid result={result} />
      )}
      <div className="row statusLine">
        {result && !error ? (
          <>
            <CheckCircle2 className="green" />
            {snapshot ? "Sample result" : "Query successful"}
            <span className="dot" /> {result.rows.length} rows{" "}
            {result.truncated && "(limited)"}
            <span className="dot" />
            <Clock3 />
            {time(result.duration)}
          </>
        ) : error ? (
          <span className="red">Check query</span>
        ) : (
          "Ready"
        )}
        <span className="ml-auto">Limit 200 rows</span>
      </div>
    </section>
  );
}
