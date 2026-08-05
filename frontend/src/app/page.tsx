import Dashboard from "@/components/dashboard";
import { readApiKey } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function Home() {
  return <Dashboard initiallyConnected={Boolean(await readApiKey())} />;
}
