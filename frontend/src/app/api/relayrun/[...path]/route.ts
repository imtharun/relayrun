import { NextResponse } from "next/server";

import { isSameOrigin, proxyTarget } from "@/lib/backend";
import { readApiKey } from "@/lib/session";

export const dynamic = "force-dynamic";
const BODY_LIMIT = 128 * 1024;

async function proxy(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const method = request.method.toUpperCase();
  if (!["GET", "POST", "PUT", "DELETE"].includes(method)) {
    return NextResponse.json({ detail: "Method not allowed" }, { status: 405 });
  }
  if (method !== "GET" && !isSameOrigin(request)) {
    return NextResponse.json({ detail: "Invalid request origin" }, { status: 403 });
  }

  const apiKey = await readApiKey();
  if (!apiKey) {
    return NextResponse.json({ detail: "Session required" }, { status: 401 });
  }
  const { path } = await context.params;
  const target = proxyTarget(path, method);
  if (!target) {
    return NextResponse.json({ detail: "Route not allowed" }, { status: 404 });
  }

  const contentLength = Number(request.headers.get("content-length") ?? "0");
  if (!Number.isFinite(contentLength) || contentLength > BODY_LIMIT) {
    return NextResponse.json({ detail: "Request is too large" }, { status: 413 });
  }

  try {
    const body = method === "GET" || method === "DELETE" ? undefined : await request.text();
    if (body && Buffer.byteLength(body, "utf8") > BODY_LIMIT) {
      return NextResponse.json({ detail: "Request is too large" }, { status: 413 });
    }
    const response = await fetch(target, {
      method,
      body,
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": apiKey,
        "X-Request-ID": crypto.randomUUID(),
      },
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(20_000),
    });
    return new NextResponse(response.body, {
      status: response.status,
      headers: {
        "Content-Type": response.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return NextResponse.json(
      { detail: "RelayRun backend is unavailable" },
      { status: 502 },
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
