import { afterEach, describe, expect, it, vi } from "vitest";

import { POST } from "../src/app/api/python/plan/route";

function planRequest(body: unknown, origin = "http://localhost:3000"): Request {
  return new Request("http://localhost:3000/api/python/plan", {
    method: "POST",
    headers: { "content-type": "application/json", origin },
    body: JSON.stringify(body),
  });
}

describe("Python plan bridge", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("returns 503 when the Python API is not configured", async () => {
    vi.stubEnv("PYTHON_API_URL", "");
    const response = await POST(planRequest({ ingredients: [] }));
    expect(response.status).toBe(503);
  });

  it("rejects cross-site writes", async () => {
    vi.stubEnv("PYTHON_API_URL", "https://python.example.com");
    const response = await POST(planRequest({ ingredients: [] }, "https://evil.example"));
    expect(response.status).toBe(403);
  });

  it("forwards valid requests to the Python service", async () => {
    vi.stubEnv("PYTHON_API_URL", "https://python.example.com/base");
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const payload = { ingredients: [{ name: "Eggs", quantity: 2, unit: "pcs" }] };
    const response = await POST(planRequest(payload));

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledWith(
      "https://python.example.com/api/plan",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
