import { useState } from "react";
import { Target, Table, api, detail, dialect } from "./types";
import { Modal } from "./common";

export function Connection({
  target,
  wid,
  choose,
  revoked,
}: {
  target: Target;
  wid: string;
  choose: () => void;
  revoked: () => Promise<void>;
}) {
  const [status, set] = useState("");
  const [busy, wait] = useState(false);
  const [confirming, confirm] = useState(false);
  async function check(action: "test" | "revoke") {
    wait(true);
    try {
      const response = await api<{ tables: number }>(
        "w/" + wid + "/" + target.id + "/" + action,
        {},
      );
      if (action === "test")
        set("Connected · " + response.tables + " tables visible");
      else await revoked();
    } catch (e) {
      set(detail(e).message);
    } finally {
      wait(false);
    }
  }
  const caps = target.capabilities;
  return (
    <section className="version">
      <button className="textButton" onClick={choose}>
        {target.name} · {dialect[target.dialect]}
      </button>
      <p>
        {caps.scope} · {caps.plan} ·{" "}
        {caps.profile ? "Profiling available" : "Estimates only"}
      </p>
      {confirming ? (
        <>
          <p className="red">
            Remove this credential from QueryPilot across all your workspaces?
            Reconnecting requires an administrator. Running operations may
            finish.
          </p>
          <div className="row gap-2">
            <button
              className="secondary"
              disabled={busy}
              onClick={() => confirm(false)}
            >
              Cancel
            </button>
            <button
              className="secondary red"
              disabled={busy}
              onClick={() => check("revoke")}
            >
              Revoke everywhere
            </button>
          </div>
        </>
      ) : (
        <div className="row gap-2">
          <button
            className="secondary"
            disabled={busy}
            onClick={() => check("test")}
          >
            Test connection
          </button>
          {target.source && (
            <button className="secondary red" onClick={() => confirm(true)}>
              Revoke
            </button>
          )}
        </div>
      )}
      <div role="status" className="mt-2">
        {busy ? "Working…" : status}
      </div>
    </section>
  );
}

type Preview = { preview_id: string; payload: unknown };
export function ContextPreview({
  path,
  prompt,
  tables,
  send,
  close,
}: {
  path: string;
  prompt: string;
  tables: Table[];
  send?: (scope: string[], id: string) => void;
  close: () => void;
}) {
  const [scope, select] = useState<string[]>([]);
  const [preview, set] = useState<Preview>();
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  async function inspect() {
    wait(true);
    fail("");
    try {
      set(
        await api<Preview>(path + "/preview", {
          action: "generate",
          scope,
          prompt,
        }),
      );
    } catch (e) {
      fail(detail(e).message);
    } finally {
      wait(false);
    }
  }
  return (
    <Modal title="Review model input" close={close}>
      <p>
        Select tables to include. The preview stays on the QueryPilot server and
        in this browser. Check your question for sensitive values.
      </p>
      <div className="scope">
        {tables.map((t) => (
          <label key={t.name} className="row gap-2">
            <input
              type="checkbox"
              disabled={busy}
              checked={scope.includes(t.name)}
              onChange={(e) => {
                set(undefined);
                select(
                  e.target.checked
                    ? [...scope, t.name]
                    : scope.filter((n) => n !== t.name),
                );
              }}
            />
            {t.name}
          </label>
        ))}
      </div>
      {preview ? (
        <>
          <p>Question and metadata · No result rows included</p>
          <pre data-testid="payload">
            {JSON.stringify(preview.payload, null, 2)}
          </pre>
          {send ? (
            <button
              className="primary"
              onClick={() => send(scope, preview.preview_id)}
            >
              Send to OpenAI
            </button>
          ) : (
            <p>Preview only. Remote generation is off.</p>
          )}
        </>
      ) : (
        <button
          className="primary mt-3"
          disabled={busy || !scope.length}
          onClick={inspect}
        >
          {busy ? "Preparing…" : "Preview input"}
        </button>
      )}
      {error && <p className="red">{error}</p>}
    </Modal>
  );
}
