import * as Dialog from "@radix-ui/react-dialog";
import {
  X,
  ChevronRight,
  KeyRound,
  Table2,
  Hash,
  Calendar,
  CaseSensitive,
  Link2,
  Search,
  RefreshCw,
  Network,
  SquareArrowOutUpRight,
  LoaderCircle,
} from "lucide-react";
import { useState } from "react";
import { Table } from "./types";

export function Logo() {
  return (
    <div className="brand">
      <svg width="33" height="33" viewBox="0 0 36 36" aria-hidden="true">
        <defs>
          <linearGradient id="brand" x1="0" x2="1" y1="0" y2="1">
            <stop stopColor="#9673ff" />
            <stop offset="1" stopColor="#4a38e3" />
          </linearGradient>
        </defs>
        <path
          d="M18 1.5L33 10v16l-7 4-6.5-4 7.2-4V14L18 9 9.3 14v8l8.7 5 5.8 3.5L18 34 3 26V10Z"
          fill="url(#brand)"
        />
        <path fill="#7865ff" d="M12.5 15.4 18 12.2l6 3.5L18 19.2Z" />
        <path fill="#5140d8" d="M12.5 15.4 18 19.2v6.3l-5.5-3.3z" />
        <path fill="#ac9dff" d="M18 19.2l6-3.5v6.5l-6 3.3z" />
      </svg>
      QueryPilot
    </div>
  );
}

export function Modal({
  title,
  close,
  wide,
  children,
}: {
  title: string;
  wide?: boolean;
  close: () => void;
  children: React.ReactNode;
}) {
  return (
    <Dialog.Root open onOpenChange={(v) => !v && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="shade" />
        <Dialog.Content
          aria-describedby={undefined}
          className={"modal " + (wide ? "wide" : "")}
        >
          <div className="row modalTitle">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close aria-label="Close dialog" className="icon ml-auto">
              <X />
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Loading() {
  return (
    <span className="row gap-2">
      <LoaderCircle className="animate-spin" />
      Loading…
    </span>
  );
}
export function Explorer({
  tables,
  refresh,
  openMap,
  preview,
  loading,
}: {
  tables: Table[];
  refresh: () => void;
  openMap: () => void;
  preview: (t: Table) => void;
  loading: boolean;
}) {
  const [expanded, set] = useState<string[]>(["customers"]);
  const [filter, search] = useState("");
  const visible = tables.filter((t) =>
    [t.name, ...t.columns.map((c) => c.name)].some((v) =>
      v.toLowerCase().includes(filter.toLowerCase()),
    ),
  );
  return (
    <section className="explorer">
      <div className="row caption">
        Schema explorer{" "}
        <button
          title="View relationships"
          onClick={openMap}
          className="icon ml-auto"
        >
          <Network />
        </button>
        <button className="icon" title="Refresh schema" onClick={refresh}>
          <RefreshCw className={loading ? "animate-spin" : ""} />
        </button>
      </div>
      <label className="search">
        <Search />
        <input
          aria-label="Search tables"
          value={filter}
          onChange={(e) => search(e.target.value)}
          placeholder="Search tables…"
        />
      </label>
      <div className="tree scroll">
        {visible.map((t) => {
          const show = expanded.includes(t.name) || !!filter;
          return (
            <div key={t.name}>
              <div className="row branch">
                <button
                  className="row grow min-w-0"
                  aria-expanded={show}
                  onClick={() =>
                    set(
                      show
                        ? expanded.filter((x) => x !== t.name)
                        : [...expanded, t.name],
                    )
                  }
                >
                  <ChevronRight className={show ? "rotate-90" : ""} />
                  <Table2 />
                  <span className="truncate">{t.name}</span>
                </button>
                <button
                  className="icon preview"
                  title={"Preview " + t.name + " in editor"}
                  onClick={() => preview(t)}
                >
                  <SquareArrowOutUpRight />
                </button>
              </div>
              {show && (
                <div className="fields">
                  {t.columns.map((c) => {
                    const Icon = c.pk
                      ? KeyRound
                      : t.foreign.some((f) => f.columns.includes(c.name))
                        ? Link2
                        : /INT|REAL|NUM|DEC|FLOAT/.test(c.type)
                          ? Hash
                          : /DATE|TIME/.test(c.type)
                            ? Calendar
                            : CaseSensitive;
                    return (
                      <div className="row" key={c.name}>
                        <Icon className={c.pk ? "key" : ""} />
                        <span className="truncate">{c.name}</span>
                        <small className="ml-auto">
                          {c.type.toLowerCase()}
                        </small>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
        {!visible.length && !loading && (
          <p className="muted p-3">No tables found</p>
        )}
      </div>
    </section>
  );
}
export function Relations({
  tables,
  preview,
}: {
  tables: Table[];
  preview: (t: Table) => void;
}) {
  const [current, select] = useState(
    tables.find((t) => t.name === "orders") || tables[0],
  );
  const [filter, search] = useState("");
  const matches = tables.filter((t) =>
    [
      t.name,
      ...t.columns.map((c) => c.name),
      ...t.foreign.map((f) => f.table),
      ...t.indexes.map((i) => i.name),
    ].some((v) => v?.toLowerCase().includes(filter.trim().toLowerCase())),
  );
  if (!current) return <p>No visible tables.</p>;
  const edges = tables
    .flatMap((t) =>
      t.foreign.map((f) => ({
        a: t.name,
        b: f.table,
        from: f.columns.join(", "),
        to: f.references.join(", "),
      })),
    )
    .filter((f) => f.a === current.name || f.b === current.name);
  return (
    <>
      <div className="row gap-3 wrap">
        <input
          aria-label="Filter relationships"
          className="input w-full"
          placeholder="Find a table, column, related table or index…"
          value={filter}
          onChange={(e) => search(e.target.value)}
        />
        {!matches.length && <p>No matching tables.</p>}
        {matches.map((t) => (
          <button
            key={t.name}
            className={current === t ? "primary" : "secondary"}
            onClick={() => select(t)}
          >
            {t.name}
          </button>
        ))}
      </div>
      <h3>{current.name} · Relationships</h3>
      {edges.map((e, i) => (
        <div className="relation" key={i}>
          <code>
            {e.a}.{e.from}
          </code>
          <span>references</span>
          <code>
            {e.b}.{e.to}
          </code>
        </div>
      ))}
      {!edges.length && <p>No declared foreign keys.</p>}
      <h3>Columns and indexes</h3>
      <div className="listbox">
        {current.columns.map((c) => (
          <div className="row gap-2" key={c.name}>
            {c.name} {c.pk && <KeyRound className="key" />}
            <code className="ml-auto">{c.type}</code>
          </div>
        ))}
        {current.indexes.map((i) => (
          <div className="row" key={i.name}>
            {i.name}{" "}
            <small className="ml-auto">
              {i.unique ? "Unique " : ""}({i.columns.join(", ")})
            </small>
          </div>
        ))}
      </div>
      <button className="primary mt-4" onClick={() => preview(current)}>
        Open table query
      </button>
    </>
  );
}
