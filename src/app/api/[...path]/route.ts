import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const maxDuration = 60;

const MAX_BODY_BYTES = 10 * 1024 * 1024;
const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
]);

/**
 * The whole backend lives in `python/`. This is the only server code left in
 * Next.js: a transparent reverse proxy that keeps the browser on one origin,
 * so session cookies and relative /api URLs keep working unchanged.
 */
function backendOrigin(): string | null {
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

async function forward(request: Request, path: string[]): Promise<Response> {
  const origin = backendOrigin();
  if (!origin) {
    return NextResponse.json(
      { error: "Backend is not configured. Set PYTHON_API_URL." },
      { status: 503 },
    );
  }

  const query = new URL(request.url).search;
  const target = `${origin}/api/${path.map(encodeURIComponent).join("/")}${query}`;
  const headers = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP.has(key.toLowerCase())) headers.append(key, value);
  });

  const body = request.method === "GET" || request.method === "HEAD" ? undefined : await request.arrayBuffer();
  if (body && body.byteLength > MAX_BODY_BYTES) {
    return NextResponse.json({ error: "That request is too large." }, { status: 413 });
  }

  const controller = new AbortController();
  const timeout: ReturnType<typeof setTimeout> = setTimeout(() => controller.abort(), 55_000);

  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body,
      signal: controller.signal,
      cache: "no-store",
      redirect: "manual",
    });

    const responseHeaders = new Headers();
    upstream.headers.forEach((value, key) => {
      if (!HOP_BY_HOP.has(key.toLowerCase())) responseHeaders.append(key, value);
    });
    const cookies = upstream.headers.getSetCookie?.() ?? [];
    if (cookies.length) {
      responseHeaders.delete("set-cookie");
      for (const cookie of cookies) responseHeaders.append("set-cookie", cookie);
    }

    return new NextResponse(await upstream.arrayBuffer(), {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  } catch {
    // Render's free instance sleeps when idle and can take ~30s to wake. A
    // plain "backend unavailable" reads like a bug, so tell people to retry.
    return NextResponse.json(
      { error: "The kitchen service is starting up. Please try again in a few seconds." },
      { status: 502, headers: { "Retry-After": "5" } },
    );
  } finally {
    clearTimeout(timeout);
  }
}

type RouteContext = { params: Promise<{ path: string[] }> };

async function handle(request: Request, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  return forward(request, path);
}

export { handle as GET, handle as POST, handle as DELETE, handle as PATCH };
