/**
 * Renders every page of the real app against a running backend
 * (API_URL, e.g. http://127.0.0.1:8765, seeded with the demo company).
 * Skipped when API_URL is not set.
 */
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import App from "../App";

const API = process.env.API_URL;
const realFetch = globalThis.fetch;

async function loginAs(email: string) {
  const res = await realFetch(`${API}/api/auth/login`, {
    method: "POST",
    body: new URLSearchParams({ username: email, password: "demo-only-password" }),
  });
  sessionStorage.setItem("sba_token", (await res.json()).access_token);
}

function open(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

describe.skipIf(!API)("app against the real API", () => {
  beforeAll(() => {
    globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) =>
      realFetch(typeof input === "string" && input.startsWith("/") ? `${API}${input}` : input, init)) as typeof fetch;
    // Recharts measures its container; jsdom has no layout.
    globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;
  });
  afterEach(() => {
    cleanup();
    sessionStorage.clear();
  });

  it("redirects to login without a token", async () => {
    open("/products");
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy();
    expect(window.location.pathname).toBe("/login");
  });

  it("overview shows KPIs and recommendations", async () => {
    await loginAs("admin@nilehome.example");
    open("/");
    expect(await screen.findByText("Revenue (net)", {}, { timeout: 20000 })).toBeTruthy();
    expect(screen.getByText("Gross margin")).toBeTruthy();
    expect(await screen.findByText(/sell below cost/, {}, { timeout: 20000 })).toBeTruthy();
    expect(screen.getByText("Team & audit")).toBeTruthy(); // admin-only nav item
  });

  it("products page flags the loss-making product", async () => {
    await loginAs("viewer@nilehome.example");
    open("/products");
    await waitFor(() => expect(screen.getAllByText('Smart TV 50"').length).toBeGreaterThan(0), { timeout: 20000 });
    expect(screen.getAllByText("Loss-making").length).toBeGreaterThan(0);
    expect(screen.queryByText("Team & audit")).toBeNull(); // viewers do not see team management
  });

  it.each([
    ["/sales", "Monthly profit and loss"],
    ["/customers", "What to do with each segment"],
    ["/forecast", "How accurate was it?"],
    ["/insights", "Insights and recommendations"],
    ["/data", "Import sales"],
  ])("%s renders", async (path, text) => {
    await loginAs("analyst@nilehome.example");
    open(path);
    expect(await screen.findByText(text, {}, { timeout: 20000 })).toBeTruthy();
  });
});
