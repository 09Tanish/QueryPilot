import { ContextPreview } from "./catalog";
import { useState, useRef } from "react";
import {
  Sparkles,
  X,
  Plus,
  BookOpen,
  ArrowUp,
  ArrowUpRight,
  Bug,
  Gauge,
  Database,
  Layers3,
  WandSparkles,
} from "lucide-react";
import { Analysis, Draft, Table, detail } from "./types";

function Orb() {
  return (
    <svg className="orb" viewBox="0 0 136 124" aria-hidden="true">
      <defs>
        <linearGradient id="strand" x1="0" y1="0.2" x2="1" y2=".8">
          <stop stopColor="#3ea9ff" />
          <stop offset=".42" stopColor="#5640fe" />
          <stop offset=".78" stopColor="#9c5aff" />
          <stop offset="1" stopColor="#e19fff" />
        </linearGradient>
      </defs>
      {Array.from({ length: 57 }, (_, i) => {
        const d = Array.from({ length: 121 }, (_, j) => {
          const a = (2 * Math.PI * j) / 120,
            t = i / 56;
          const r =
            36 +
            10 * Math.cos(3 * a + 3 * t) +
            6 * Math.sin(2 * a + 5 * t) +
            8 * t;
          return (
            (j ? "L" : "M") +
            (68 + r * Math.cos(a + 0.55 * t)).toFixed(2) +
            " " +
            (62 + r * 0.95 * Math.sin(a + 0.55 * t)).toFixed(2)
          );
        }).join(" ");
        return (
          <path
            key={i}
            d={d}
            fill="none"
            stroke="url(#strand)"
            strokeWidth=".85"
            opacity=".84"
          />
        );
      })}
    </svg>
  );
}
const quick = [
  { name: "Explain this query", icon: BookOpen, key: "Explain" },
  { name: "Optimize query", icon: Gauge, key: "Optimize" },
  { name: "Find and fix errors", icon: Bug, key: "Debug" },
  { name: "Suggest indexes", icon: Layers3, key: "Indexes" },
];
type Props = {
  hide: () => void;
  tables: Table[];
  model: boolean;
  analyze: () => Promise<Analysis>;
  path: string;
  generate: (
    prompt: string,
    remote: boolean,
    scope?: string[],
    preview_id?: string,
  ) => Promise<Draft>;
  insert: (sql: string, question: string) => void;
  compare: (sql: string) => void;
  sample: boolean;
};
export function Assistant({
  hide,
  tables,
  model,
  analyze,
  path,
  generate,
  insert,
  compare,
  sample,
}: Props) {
  const [prompt, setPrompt] = useState("");
  const [title, setTitle] = useState("");
  const [remote, useRemote] = useState(false);
  const [question, setQuestion] = useState("");
  const [draft, setDraft] = useState<Draft>();
  const [info, setInfo] = useState<Analysis>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  function clear() {
    setTitle("");
    setInfo(undefined);
    setDraft(undefined);
    setError("");
    setPrompt("");
  }
  const [preview, showPreview] = useState(false);
  async function ask(key: string, scope?: string[], previewId?: string) {
    if (key === "Generate" && remote && !previewId) {
      showPreview(true);
      return;
    }
    if (loading) return;
    setQuestion(prompt);
    clear();
    setLoading(true);
    setTitle(key);
    try {
      if (key === "Generate") {
        const answer = await generate(prompt, remote, scope, previewId);
        setDraft(answer);
        if ("clarification" in answer) setPrompt(prompt);
      } else setInfo(await analyze());
    } catch (e) {
      if (key === "Generate") setPrompt(prompt);
      setError(detail(e).message);
    } finally {
      setLoading(false);
    }
  }
  return (
    <aside className="assistant">
      {preview && (
        <ContextPreview
          path={path}
          tables={tables}
          prompt={prompt}
          close={() => showPreview(false)}
          send={
            remote && prompt.trim()
              ? (scope, id) => {
                  showPreview(false);
                  ask("Generate", scope, id);
                }
              : undefined
          }
        />
      )}
      <header className="row gap-2">
        <Sparkles className="purple" />
        Pilot AI
        <button
          className="icon ml-auto"
          title="New conversation"
          disabled={loading}
          onClick={clear}
        >
          <Plus />
        </button>
        <button className="icon" title="Hide assistant" onClick={hide}>
          <X />
        </button>
      </header>
      <div className="assistantBody scroll">
        {!title ? (
          <>
            <div className="welcome">
              <Orb />
              <h2>How can I help?</h2>
              <p>Ask a question about your data or improve your SQL.</p>
            </div>
            <div className="quick">
              {quick.map(({ name, key, icon: Icon }) => (
                <button className="row" key={key} onClick={() => ask(key)}>
                  <Icon />
                  {name}
                  <ArrowUpRight className="ml-auto" />
                </button>
              ))}
            </div>
          </>
        ) : (
          <div className="answer">
            <h3>
              {title === "Generate"
                ? draft && "clarification" in draft
                  ? "Clarify your question"
                  : "SQL draft"
                : quick.find((a) => a.key === title)?.name}
            </h3>
            {loading && <p>Checking your schema…</p>}
            {error && <p className="red">{error}</p>}
            {draft && "clarification" in draft && (
              <>
                <p>{draft.clarification}</p>
                {draft.choices.map((choice) => (
                  <button
                    key={choice}
                    className="secondary choice"
                    onClick={() => {
                      clear();
                      setPrompt(choice);
                      input.current?.focus();
                    }}
                  >
                    {choice}
                  </button>
                ))}
                <p>Edit your question below and submit again.</p>
              </>
            )}
            {draft && "sql" in draft && (
              <>
                <p>{draft.explanation}</p>
                <pre>{draft.sql}</pre>
                <button
                  className="primary"
                  onClick={() => insert(draft.sql, question)}
                >
                  Open in new tab
                </button>
              </>
            )}
            {info && title === "Explain" && (
              <ol>
                {info.steps.map((v, i) => (
                  <li key={i}>{v}</li>
                ))}
              </ol>
            )}
            {info && title === "Debug" && (
              <>
                <p>
                  SQL parsed successfully. Table and column references resolved.
                </p>
                {info.advice.map((a) => (
                  <p key={a}>{a}</p>
                ))}
                <p>Review the results to check the business logic.</p>
              </>
            )}
            {info &&
              title === "Indexes" &&
              (info.indexes.length ? (
                info.indexes.map((v) => <p key={v}>{v}</p>)
              ) : (
                <p>
                  No uncovered simple filter found. Check the plan before
                  changing indexes.
                </p>
              ))}
            {info && title === "Optimize" && (
              <>
                {info.advice.map((v) => (
                  <p key={v}>{v}</p>
                ))}
                {info.candidate ? (
                  <>
                    <pre>{info.candidate}</pre>
                    <button
                      className="primary"
                      onClick={() => compare(info.candidate!)}
                    >
                      Compare queries
                    </button>
                  </>
                ) : (
                  <p>
                    No automatic rewrite is available. Check the plan for
                    expensive scans or sorts.
                  </p>
                )}
                {info.indexes.map((v) => (
                  <p key={v}>{v}</p>
                ))}
              </>
            )}
            {!loading && (
              <button className="secondary mt-4" onClick={clear}>
                Back to actions
              </button>
            )}
          </div>
        )}
      </div>
      <div className="composerWrap">
        {!title && !prompt && (
          <button
            className="example"
            onClick={() => {
              setPrompt(
                sample
                  ? "Monthly revenue"
                  : "Show 10 " + (tables[0]?.name ?? "rows"),
              );
              input.current?.focus();
            }}
          >
            <WandSparkles />
            Try “
            {sample
              ? "Monthly revenue"
              : "Show 10 " + (tables[0]?.name ?? "rows")}
            ”
          </button>
        )}
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            if (prompt.trim()) ask("Generate");
          }}
        >
          <textarea
            ref={input}
            maxLength={1500}
            aria-label="Ask Pilot AI"
            placeholder="Ask Pilot to write SQL…"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
          />
          <div className="row">
            <button
              type="button"
              title="Review model input"
              className="context"
              onClick={() => showPreview(true)}
            >
              <Database />
              {tables.length} tables
            </button>
            <button
              disabled={loading || !prompt.trim()}
              className="send ml-auto"
              title="Generate SQL"
            >
              <ArrowUp />
            </button>
          </div>
        </form>
        {model ? (
          <label className="row consent">
            <input
              type="checkbox"
              checked={remote}
              onChange={(e) => useRemote(e.target.checked)}
            />
            Review input before using OpenAI
          </label>
        ) : (
          <div className="local">
            <span className="greenDot" />
            Local mode · Schema aware
          </div>
        )}
      </div>
    </aside>
  );
}
