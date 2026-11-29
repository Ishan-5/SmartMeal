import { afterEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "../src/app/api/[...path]/route";

const context = (path: string[]) => ({ params: Promise.resolve({ path }) });

function apiRequest(path: string, method = "GET", body?: string): Request {
  return new Request(`http://localhost:3000/api/${path}`, {
    method,
    headers: { origin: "http://localhost:3000", "content-type": "application/json" },
    body,
  });
}

describe("Python backend proxy", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("returns 503 when the backend URL is missing", async () => {
    vi.stubEnv("PYTHON_API_URL", "");
    const response = await GET(apiRequest("status"), context(["status"]));
    expect(response.status).toBe(503);
    expect((await response.json()).error).toContain("PYTHON_API_URL");
  });

  it("forwards paths, query strings, cookies and status codes", async () => {
    vi.stubEnv("PYTHON_API_URL", "https://python.example.com/base");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 201,
        headers: { "content-type": "application/json", "set-cookie": "smartmeal_session=abc; Path=/" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const body = JSON.stringify({ ok: true });
    const request = new Request("http://localhost:3000/api/plans?limit=5", {
      method: "POST",
      headers: { cookie: "smartmeal_session=old", "content-type": "application/json" },
      body,
    });
    const response = await POST(request, context(["plans"]));

    expect(response.status).toBe(201);
    expect(await response.json()).toEqual({ ok: true });
    expect(response.headers.get("set-cookie")).toContain("smartmeal_session=abc");
    expect(fetchMock).toHaveBeenCalledWith(
      "https://python.example.com/api/plans?limit=5",
      expect.objectContaining({ method: "POST", body: expect.any(ArrayBuffer) }),
    );
  });

  it("rejects bodies larger than 10 MiB", async () => {
    vi.stubEnv("PYTHON_API_URL", "https://python.example.com");
    const response = await POST(apiRequest("scan", "POST", "x".repeat(10 * 1024 * 1024 + 1)), context(["scan"]));
    expect(response.status).toBe(413);
  });

  it("returns 502 when the backend cannot be reached", async () => {
    vi.stubEnv("PYTHON_API_URL", "https://python.example.com");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    const response = await GET(apiRequest("health"), context(["health"]));
    expect(response.status).toBe(502);
  });
});
