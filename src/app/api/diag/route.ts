import https from "node:https";
import dns from "node:dns/promises";

import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type ProbeResult = {
  family?: number;
  status?: number;
  ms: number;
  body?: string;
  error?: string;
  code?: string;
};

function probe(hostname: string, family: 4 | 6): Promise<ProbeResult> {
  return new Promise((resolve) => {
    const started = Date.now();
    const request = https.get(
      {
        hostname,
        path: "/api/status",
        family,
        timeout: 8000,
        headers: { "user-agent": "smartmeal-diag" },
      },
      (response) => {
        let body = "";
        response.setEncoding("utf8");
        response.on("data", (chunk: string) => {
          body += chunk;
        });
        response.on("end", () =>
          resolve({ family, status: response.statusCode, ms: Date.now() - started, body: body.slice(0, 160) }),
        );
      },
    );
    request.on("timeout", () => request.destroy(new Error("timeout")));
    request.on("error", (error: NodeJS.ErrnoException) =>
      resolve({ family, error: error.message, code: error.code, ms: Date.now() - started }),
    );
  });
}

export async function GET() {
  const raw = process.env.PYTHON_API_URL?.trim() ?? "";
  let host = "";
  try {
    host = new URL(raw).hostname;
  } catch {
    host = "";
  }

  let resolved: unknown;
  try {
    resolved = await dns.lookup(host, { all: true });
  } catch (error) {
    resolved = { error: (error as Error).message };
  }

  const [ipv4, ipv6, plainFetch] = await Promise.all([
    host ? probe(host, 4) : Promise.resolve({ ms: 0, error: "no host" }),
    host ? probe(host, 6) : Promise.resolve({ ms: 0, error: "no host" }),
    host
      ? fetch(`https://${host}/api/status`, { signal: AbortSignal.timeout(8000) })
          .then(async (response) => ({ status: response.status, body: (await response.text()).slice(0, 160) }))
          .catch((error: Error & { cause?: { code?: string } }) => ({
            error: error.message,
            cause: error.cause?.code,
          }))
      : Promise.resolve({ error: "no host" }),
  ]);

  return NextResponse.json({
    sha: process.env.VERCEL_GIT_COMMIT_SHA,
    region: process.env.VERCEL_REGION,
    appUrl: process.env.APP_URL,
    pythonHost: host,
    pythonProtocol: raw.startsWith("https://") ? "https" : raw ? "other" : "unset",
    dns: resolved,
    ipv4,
    ipv6,
    plainFetch,
  });
}
