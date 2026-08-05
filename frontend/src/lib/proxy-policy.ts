const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

const ROUTES: Record<string, ReadonlySet<string>> = {
  "api-keys": new Set(["POST"]),
  credentials: new Set(["GET", "POST"]),
  executions: new Set(["GET"]),
  workflows: new Set(["GET", "POST"]),
};

export function isAllowedProxyRoute(path: string[], method: string): boolean {
  if (path.length < 1 || path.length > 2) return false;
  const [collection, resourceId] = path;
  const allowedMethods = ROUTES[collection];
  if (!allowedMethods) return false;
  if (!resourceId) return allowedMethods.has(method);
  return (
    ["executions", "workflows"].includes(collection) &&
    UUID_PATTERN.test(resourceId) &&
    (collection === "executions"
      ? method === "GET"
      : new Set(["GET", "PUT", "DELETE"]).has(method))
  );
}
