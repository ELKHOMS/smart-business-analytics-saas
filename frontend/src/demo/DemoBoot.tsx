import { useEffect, useState, type ReactNode } from "react";
import { startBrowserApi } from "./browserApi";

let started: Promise<void> | null = null;

/** Shows progress while the in-browser backend starts, then renders the app. */
export default function DemoBoot({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState("Starting…");
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  const [error, setError] = useState("");
  useEffect(() => {
    started ??= startBrowserApi((t) => setStatus(t));
    started.then(() => setState("ready"), (e: Error) => { setError(e.message); setState("failed"); });
  }, []);
  if (state === "ready") return <>{children}</>;
  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand big"><img src="/favicon.svg" alt="" width={36} height={36} /> Smart Business Analytics</div>
        {state === "loading" ? (
          <>
            <p><strong>{status}</strong></p>
            <p className="muted small">
              This live demo runs the project's real Python backend (FastAPI, pandas, statsmodels) inside your browser
              with WebAssembly, so it needs no server. The first visit downloads about 35 MB; later visits are faster.
              The data is synthetic, and anything you change resets when you reload.
            </p>
          </>
        ) : (
          <div className="alert error">The demo could not start: {error}. Try reloading, or use a recent Chrome, Edge or Firefox.</div>
        )}
      </div>
    </div>
  );
}
