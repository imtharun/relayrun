import "server-only";

import { isAllowedProxyRoute } from "@/lib/proxy-policy";

export function backendBaseUrl(): URL {
  const value = process.env.RELAYRUN_API_URL ?? "http://127.0.0.1:8000";
  const url = new URL(value);
  const localHostnames = new Set(["127.0.0.1", "localhost", "::1"]);
  if (
    url.username ||
    url.password ||
    (url.protocol !== "https:" && !localHostnames.has(url.hostname))
  ) {
    throw new Error("RELAYRUN_API_URL must be HTTPS or a local development URL");
  }
  url.pathname = "/";
  url.search = "";
  url.hash = "";
  return url;
}

export function proxyTarget(path: string[], method: string): URL | null {
  if (!isAllowedProxyRoute(path, method)) return null;
  return new URL(
    `api/v1/${path.map(encodeURIComponent).join("/")}`,
    backendBaseUrl(),
  );
}

export function isSameOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  const protocol =
    request.headers.get("x-forwarded-proto") ??
    (process.env.NODE_ENV === "production" ? "https" : "http");
  if (!origin || !host) {
    return false;
  }
  try {
    return new URL(origin).origin === `${protocol}://${host}`;
  } catch {
    return false;
  }
}

export async function verifyApiKey(apiKey: string): Promise<boolean> {
  try {
    const response = await fetch(new URL("api/v1/workflows", backendBaseUrl()), {
      headers: { "X-API-Key": apiKey },
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
    });
    return response.ok;
  } catch {
    return false;
  }
}
