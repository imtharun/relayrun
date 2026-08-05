import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { backendBaseUrl, isSameOrigin, verifyApiKey } from "@/lib/backend";
import { SESSION_COOKIE } from "@/lib/session";
import { decryptApiKey, encryptApiKey } from "@/lib/session-crypto";

export const dynamic = "force-dynamic";

export async function GET() {
  const encrypted = (await cookies()).get(SESSION_COOKIE)?.value;
  const connected = Boolean(encrypted && decryptApiKey(encrypted));
  return NextResponse.json({
    connected,
    webhookBaseUrl: connected ? backendBaseUrl().origin : null,
  });
}

export async function POST(request: Request) {
  if (!isSameOrigin(request)) {
    return NextResponse.json({ detail: "Invalid request origin" }, { status: 403 });
  }
  const contentLength = Number(request.headers.get("content-length") ?? "0");
  if (!Number.isFinite(contentLength) || contentLength > 4096) {
    return NextResponse.json({ detail: "Request is too large" }, { status: 413 });
  }

  let apiKey: string;
  try {
    const body = (await request.json()) as { apiKey?: unknown };
    apiKey = typeof body.apiKey === "string" ? body.apiKey.trim() : "";
  } catch {
    return NextResponse.json({ detail: "Invalid JSON body" }, { status: 400 });
  }
  if (apiKey.length < 16 || apiKey.length > 256 || !(await verifyApiKey(apiKey))) {
    return NextResponse.json({ detail: "Invalid API key" }, { status: 401 });
  }

  (await cookies()).set(SESSION_COOKIE, encryptApiKey(apiKey), {
    httpOnly: true,
    maxAge: 60 * 60 * 8,
    path: "/",
    sameSite: "strict",
    secure: process.env.NODE_ENV === "production",
    priority: "high",
  });
  return NextResponse.json({ connected: true });
}

export async function DELETE(request: Request) {
  if (!isSameOrigin(request)) {
    return NextResponse.json({ detail: "Invalid request origin" }, { status: 403 });
  }
  (await cookies()).delete(SESSION_COOKIE);
  return new NextResponse(null, { status: 204 });
}
