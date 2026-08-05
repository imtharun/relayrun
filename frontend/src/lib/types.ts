export type ActionType = "log" | "http_request";

export interface WorkflowStep {
  id: string;
  position: number;
  action_type: ActionType;
  config: Record<string, unknown>;
}

export interface Workflow {
  id: string;
  name: string;
  is_active: boolean;
  webhook_token: string;
  version: number;
  steps: WorkflowStep[];
  created_at: string;
  updated_at: string;
}

export interface Execution {
  id: string;
  workflow_id: string;
  status: "pending" | "running" | "succeeded" | "failed" | "dead_letter";
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface Credential {
  id: string;
  name: string;
  created_at: string;
}
