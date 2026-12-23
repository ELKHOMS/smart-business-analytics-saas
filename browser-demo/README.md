# Browser demo (static, no server)

A live demo that needs no backend server: the React app is built as a static site,
and the **real FastAPI backend** (`backend/app`, unchanged) runs inside the visitor's
browser with [Pyodide](https://pyodide.org) (CPython compiled to WebAssembly).

How a request flows:

```
React page --fetch("/api/...")--> browserApi.ts --postMessage--> worker.ts (Web Worker)
   --> Pyodide --> bridge.handle() --> FastAPI ASGI app --> SQLite (in memory) --> response
```

* `frontend/src/demo/` — the Web Worker, the `fetch` hook for `/api/*` and the loading screen.
  They are only bundled when the app is built with `VITE_BROWSER_DEMO=1`.
* `bridge.py` — calls the ASGI app directly. Two shims for WebAssembly: sync endpoints run
  inline (no threads), and `hashlib.pbkdf2_hmac` gets a pure-Python fallback (Pyodide's
  hashlib has no OpenSSL).
* `build_db.py` — builds the same synthetic "Nile Home Store (demo)" database as the server.
  Demo password hashes use 20,000 PBKDF2 rounds instead of 310,000 so sign-in stays quick
  in WebAssembly; the round count is stored in each hash, so the server code is unchanged.
* `build.sh` — builds everything into `browser-demo/dist` (about 4 MB). Pyodide and its
  packages (pandas, statsmodels, SciPy…, about 35 MB on the first visit) load from the
  jsDelivr CDN; set `VITE_PYODIDE_URL` to host them yourself.

Limits: the database lives in the tab, so sign-ups, uploads and user changes reset on
reload; the first load takes 10–30 seconds depending on the connection.

```bash
./browser-demo/build.sh                     # -> browser-demo/dist (any static host)
python -m pytest browser-demo -q            # the bridge, run under CPython
```

Hosting: live at https://elkhoms-business-analytics.pages.dev (Cloudflare Pages, free plan,
Direct Upload of `dist`). The same build is kept on the `browser-demo-site` branch.
