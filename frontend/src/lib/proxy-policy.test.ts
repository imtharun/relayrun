import { describe, expect, it } from "vitest";

import { isAllowedProxyRoute } from "./proxy-policy";

const WORKFLOW_ID = "c96059a1-1acf-4b36-a4ba-64dbebad83f5";

describe("backend proxy allowlist", () => {
  it("allows only the management routes used by the dashboard", () => {
    expect(isAllowedProxyRoute(["workflows"], "GET")).toBe(true);
    expect(isAllowedProxyRoute(["workflows", WORKFLOW_ID], "PUT")).toBe(true);
    expect(isAllowedProxyRoute(["executions", WORKFLOW_ID], "GET")).toBe(true);
    expect(isAllowedProxyRoute(["credentials"], "POST")).toBe(true);
  });

  it("blocks webhooks, path traversal, and unsupported mutations", () => {
    expect(isAllowedProxyRoute(["hooks", "token"], "POST")).toBe(false);
    expect(isAllowedProxyRoute(["workflows", "..", "metrics"], "GET")).toBe(false);
    expect(isAllowedProxyRoute(["executions"], "DELETE")).toBe(false);
    expect(isAllowedProxyRoute(["executions", WORKFLOW_ID], "DELETE")).toBe(false);
  });
});
