/// <reference lib="webworker" />
// Browser demo: a Web Worker that runs the real FastAPI backend in Pyodide
// (Python compiled to WebAssembly). The page sends it API requests; it answers
// with the ASGI app's response. See browser-demo/README.md.

declare const self: DedicatedWorkerGlobalScope;

const PYODIDE_URL = import.meta.env.VITE_PYODIDE_URL ?? "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const PACKAGES = ["numpy", "pandas", "scipy", "statsmodels", "fastapi", "sqlalchemy", "pydantic", "idna", "dnspython"];

type Req = { id: number; method: string; path: string; query: string; headers: [string, string][]; body: Uint8Array };

// eslint-disable-next-line @typescript-eslint/no-explicit-any
let handle: any = null;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
let pyodide: any = null;

const status = (text: string) => self.postMessage({ type: "status", text });

async function boot() {
  const root = new URL("/py/", self.location.origin).href;
  status("Loading Python (WebAssembly)…");
  const { loadPyodide } = await import(/* @vite-ignore */ `${PYODIDE_URL}pyodide.mjs`);
  pyodide = await loadPyodide({ indexURL: PYODIDE_URL });
  const manifest = await (await fetch(`${root}manifest.json`)).json() as { wheels: string[] };
  status("Loading pandas, statsmodels and FastAPI…");
  const errors: string[] = [];
  await pyodide.loadPackage(PACKAGES, { messageCallback: () => {}, errorCallback: (m: string) => errors.push(m) });
  if (errors.length) throw new Error(errors.join("; "));
  // Pure-Python wheels that are not part of the Pyodide distribution: unpack them straight into site-packages.
  for (const wheel of manifest.wheels) {
    const res = await fetch(`${root}wheels/${wheel}`);
    if (!res.ok) throw new Error(`${wheel}: HTTP ${res.status}`);
    pyodide.unpackArchive(new Uint8Array(await res.arrayBuffer()), "wheel");
  }
  status("Loading the demo database…");
  const [db, app, bridge] = await Promise.all(["saas.db", "app.zip", "bridge.py"].map(async (f) => {
    const res = await fetch(`${root}${f}`);
    if (!res.ok) throw new Error(`${f}: HTTP ${res.status}`);
    return new Uint8Array(await res.arrayBuffer());
  }));
  pyodide.FS.writeFile("/home/pyodide/saas.db", db);
  pyodide.unpackArchive(app, "zip", { extractDir: "/home/pyodide" });
  pyodide.FS.writeFile("/home/pyodide/bridge.py", bridge);
  status("Starting the API…");
  await pyodide.runPythonAsync("import sys; sys.path.insert(0, '/home/pyodide'); import bridge");
  handle = pyodide.globals.get("bridge").handle;
}

const ready = boot().then(
  () => self.postMessage({ type: "ready" }),
  (err: unknown) => self.postMessage({ type: "failed", text: String((err as Error)?.message ?? err) }),
);

self.onmessage = async (e: MessageEvent<Req>) => {
  const r = e.data;
  await ready;
  try {
    const out = await handle(r.method, r.path, r.query, pyodide.toPy(r.headers), pyodide.toPy(r.body));
    const js = out.toJs({ dict_converter: Object.fromEntries });
    out.destroy();
    const body = new Uint8Array(js.body);
    self.postMessage({ type: "response", id: r.id, status: js.status, headers: js.headers, body }, [body.buffer]);
  } catch (err) {
    const body = new TextEncoder().encode(JSON.stringify({ detail: String((err as Error)?.message ?? err).slice(-300) }));
    self.postMessage({ type: "response", id: r.id, status: 500, headers: [["content-type", "application/json"]], body });
  }
};
