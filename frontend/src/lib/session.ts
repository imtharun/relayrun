import "server-only";

import { cookies } from "next/headers";

import { decryptApiKey } from "@/lib/session-crypto";

export const SESSION_COOKIE = "relayrun_session";

export async function readApiKey(): Promise<string | null> {
  const value = (await cookies()).get(SESSION_COOKIE)?.value;
  return value ? decryptApiKey(value) : null;
}
