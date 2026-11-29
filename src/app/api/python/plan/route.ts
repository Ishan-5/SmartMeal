import { NextResponse } from "next/server";

import { consumeRateLimit, requestKey } from "@/lib/rate-limit";
import { isSameOriginRequest } from "@/lib/security";

export const runtime = "nodejs";
export const maxDuration = 60;

/** Optional bridge to the FastAPI service in `python/`. The Next.js planner keeps working without it. */
function pythonApiOrigin(): string | null {
  const raw = process.env.PYTHON_API_URL?.trim();
  if (!raw) return null;

  try {
    const url = new URL(raw);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    return url.origin;
  } catch {
    return null;
  }
}

export async function POST(request: Request) {
  if (!isSameOriginRequest(request)) {
    return NextResponse.json({ error: "Invalid request origin." }, { status: 403 });
  }

  const origin = pythonApiOrigin();
  if (!origin) {
    return NextResponse.json(
      { error: "Python API is not configured. Set PYTHON_API_URL to enable it." },
      { status: 503 },
    );
  }

  const limit = consumeRateLimit(`python-plan:${requestKey(request)}`, 30, 60 * 60 * 1000);
  if (!limit.allowed) {
    return NextResponse.json(
      { error: "Too many plans right now. Please try again in a little while." },
      { status: 429, headers: { "Retry-After": String(limit.retryAfterSeconds) } },
    );
  }

  let body: string;
  try {
    body = await request.text();
    if (body.length > 100_000) {
      return NextResponse.json({ error: "That request is too large." }, { status: 413 });
    }
    JSON.parse(body);
  } catch {
    return NextResponse.json({ error: "Invalid request." }, { status: 400 });
  }

  const controller = new AbortController();
  const timeout: ReturnType<typeof setTimeout> = setTimeout(() => controller.abort(), 15_000);

  try {
    const upstream = await fetch(`${origin}/api/plan`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body,
      signal: controller.signal,
      cache: "no-store",
    });
    const text = await upstream.text();
    return new NextResponse(text || "{}", {
      status: upstream.status,
      headers: { "content-type": "application/json" },
    });
  } catch {
    return NextResponse.json({ error: "The Python planner is unavailable right now." }, { status: 502 });
  } finally {
    clearTimeout(timeout);
  }
}
