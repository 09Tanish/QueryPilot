export type Source = {
  id: string;
  name: string;
  dialect: "sqlite" | "postgres" | "mysql";
};
export type Target = Source & {
  source: string | null;
  capabilities: { scope: string; plan: string; profile: boolean };
};
export type Space = { id: string; name: string; targets: Target[] };
export type User = {
  email: string | null;
  id: string;
  spaces: Space[];
  sources: Source[];
};
export type Config = { local: boolean; model: boolean };
export type Column = {
  name: string;
  type: string;
  pk: boolean;
  nullable: boolean;
};
export type Table = {
  name: string;
  columns: Column[];
  indexes: { name: string; columns: string[]; unique: boolean }[];
  foreign: { columns: string[]; table: string; references: string[] }[];
};
export type Node = {
  label: string;
  depth: number;
  warning: boolean;
  cost?: number;
  rows?: number;
  ms?: number;
};
export type Result = {
  rows: (string | number | null | boolean)[][];
  columns: string[];
  duration: number;
  plan: Node[];
  truncated: boolean;
};
export type Schema = {
  version?: string;
  checked?: number;
  changes?: Record<"added" | "removed" | "changed", string[]>;
  tables: Table[];
  starter: { sql: string; result: Result } | null;
};
export type Log = {
  id: number;
  action: string;
  fingerprint: string | null;
  at: number;
  duration: number | null;
  rows: number | null;
  status: string;
};
export type Version = {
  question?: string;
  verification?: "verified" | "stale" | "unchecked";
  id: number;
  sql: string;
  name: string;
  notes: string;
  at: number;
};
export type Activity = { events: Log[]; saved: Version[] };
export type Analysis = {
  steps: string[];
  advice: string[];
  indexes: string[];
  formatted: string;
  candidate: string | null;
};
export type Draft =
  | { sql: string; explanation: string }
  | { clarification: string; choices: string[] };
export type Detail = {
  message: string;
  line?: number;
  column?: number;
  suggestion?: string;
};
export class ApiError extends Error {
  constructor(
    public detail: Detail,
    public status: number,
  ) {
    super(detail.message);
  }
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: { "X-QueryPilot": "1", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  const data = await response
    .json()
    .catch(() => ({ detail: "The service could not complete your request." }));
  if (!response.ok) {
    if (response.status === 401 && path.startsWith("w/"))
      window.dispatchEvent(new Event("expired"));
    throw new ApiError(
      typeof data.detail === "string" ? { message: data.detail } : data.detail,
      response.status,
    );
  }
  return data;
}
export const detail = (error: unknown): Detail =>
  error instanceof ApiError
    ? error.detail
    : { message: "Could not reach QueryPilot. Please retry." };
export const dialect = {
  sqlite: "SQLite",
  postgres: "PostgreSQL",
  mysql: "MySQL",
};
export const time = (ms: number) =>
  ms < 1000 ? ms.toFixed(2) + " ms" : (ms / 1000).toFixed(2) + " s";
export type Review = {
  effective: string;
  review_id: string;
  expires: number;
  action: string;
  sql: string;
};
export async function review(path: string, sql: string, action: string) {
  const response = await api<Review>(path + "/review", { sql, action });
  return { ...response, sql, action };
}
export function submit(path: string, r: Review) {
  return api<Result>(path + "/query", {
    action: r.action,
    sql: r.sql,
    approved: true,
    review_id: r.review_id,
  });
}
