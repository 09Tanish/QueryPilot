"use client";
import { useEffect, useState, useRef } from "react";
import { ArrowRight } from "lucide-react";
import { User, Config, api, ApiError, detail } from "../components/types";
import { Logo, Loading } from "../components/common";
import Workspace from "../components/workspace";

export default function Home() {
  const [user, set] = useState<User>();
  const [config, configure] = useState<Config>();
  const [busy, wait] = useState(true);
  const [register, create] = useState(false);
  const [err, error] = useState("");
  const [dark, theme] = useState(false);
  const started = useRef(false);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [dark]);
  function toggle() {
    localStorage.setItem("qp-dark", String(!dark));
    theme(!dark);
  }
  async function sign(mode: string, email = "", password = "") {
    wait(true);
    error("");
    try {
      await api("auth", { mode, email, password });
      set(await api<User>("me"));
      localStorage.removeItem("qp-out");
    } catch (e) {
      error(detail(e).message);
    } finally {
      wait(false);
    }
  }
  function clear() {
    localStorage.setItem("qp-out", "1");
    set(undefined);
  }
  async function init() {
    wait(true);
    error("");
    try {
      const cfg = await api<Config>("config");
      configure(cfg);
      try {
        set(await api<User>("me"));
      } catch (e) {
        if (!(e instanceof ApiError && e.status === 401)) throw e;
        if (cfg.local && !localStorage.getItem("qp-out")) await sign("demo");
      }
    } catch (e) {
      error(detail(e).message);
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    if (!started.current) {
      started.current = true;
      theme(localStorage.getItem("qp-dark") === "true");
      void init();
    }
    window.addEventListener("expired", clear);
    return () => window.removeEventListener("expired", clear);
  }, []);
  if (user && config)
    return (
      <Workspace
        key={user.id}
        user={user}
        setUser={set}
        config={config}
        dark={dark}
        toggle={toggle}
        logout={async () => {
          await api("logout", {});
          clear();
        }}
      />
    );
  return (
    <div className="splash">
      <div className="login">
        <Logo />
        {busy ? (
          <Loading />
        ) : !config ? (
          <>
            <p>{err}</p>
            <button className="primary" onClick={init}>
              Retry
            </button>
          </>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              sign(
                register ? "register" : "login",
                String(form.get("email")),
                String(form.get("password")),
              );
            }}
          >
            <h2>
              {register ? "Create your account" : "Sign in to your workspace"}
            </h2>
            <label>
              Email
              <input type="email" name="email" required className="input" />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                required
                minLength={12}
                placeholder="At least 12 characters"
                className="input"
              />
            </label>
            {err && <p className="red">{err}</p>}
            <button className="primary w-full">
              {register ? "Create account" : "Sign in"}
              <ArrowRight />
            </button>
            {config.local && (
              <>
                <button
                  type="button"
                  className="secondary w-full mt-2"
                  onClick={() => create(!register)}
                >
                  {register ? "Sign in instead" : "Create an account"}
                </button>
                <button
                  type="button"
                  className="textButton mt-4"
                  onClick={() => sign("demo")}
                >
                  Open sample workspace
                </button>
              </>
            )}
          </form>
        )}
      </div>
    </div>
  );
}
