// Browser demo: route fetch("/api/...") to the Python backend running in a Web Worker.
// Everything else (the page, its assets) goes to the network as usual.

type Pending = { resolve: (r: Response) => void; reject: (e: Error) => void };

export function startBrowserApi(onStatus: (text: string) => void): Promise<void> {
  const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  const pending = new Map<number, Pending>();
  let nextId = 1;

  const ready = new Promise<void>((resolve, reject) => {
    worker.onmessage = (e: MessageEvent) => {
      const m = e.data;
      if (m.type === "status") onStatus(m.text);
      else if (m.type === "ready") resolve();
      else if (m.type === "failed") reject(new Error(m.text));
      else if (m.type === "response") {
        const p = pending.get(m.id);
        pending.delete(m.id);
        // 204/304 responses must not carry a body.
        const body = m.status === 204 || m.status === 304 ? null : m.body;
        p?.resolve(new Response(body, { status: m.status, headers: m.headers }));
      }
    };
    worker.onerror = (e) => reject(new Error(e.message || "The demo backend failed to start"));
  });

  const networkFetch = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input), window.location.href);
    if (url.origin !== window.location.origin || !url.pathname.startsWith("/api/")) return networkFetch(input, init);
    // Let the browser serialise the body (JSON, form fields or a multipart upload) exactly as it would on the wire.
    const req = new Request(url, init);
    const body = new Uint8Array(await req.arrayBuffer());
    const headers = [...req.headers.entries()] as [string, string][];
    await ready;
    return new Promise<Response>((resolve, reject) => {
      const id = nextId++;
      pending.set(id, { resolve, reject });
      worker.postMessage({ id, method: req.method, path: url.pathname, query: url.search.slice(1), headers, body }, [body.buffer]);
    });
  };
  return ready;
}
