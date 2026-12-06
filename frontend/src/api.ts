export type ApiError = Error & { status?: number };
const csrfName = "phishguard_csrf";

function csrfValue(): string {
  const part = document.cookie.split("; ").find((item) => item.startsWith(csrfName + "="));
  return part ? decodeURIComponent(part.slice(csrfName.length + 1)) : "";
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const bodyIsForm = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body && !bodyIsForm && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = csrfValue();
  if (token && init.method && init.method.toUpperCase() !== "GET") {
    headers.set("X-CSRF-Token", token);
  }
  const response = await fetch(path, { ...init, headers, credentials: "include" });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    let message = "Request failed. Please try again.";
    if (typeof payload.detail === "string") message = payload.detail;
    else if (typeof payload.message === "string") message = payload.message;
    const error = new Error(message) as ApiError;
    error.status = response.status;
    throw error;
  }
  return payload as T;
}

export type User = { id: string; email: string; created_at: number };
export type Analysis = {
  analysis_id: string;
  type: "url" | "message" | "screenshot";
  classification: string;
  risk_level: string;
  model_version?: string;
  model_id?: string;
  model_revision?: string;
  phishing_score_uncalibrated?: number;
  probability_calibrated?: boolean;
  explanation_method?: string;
  explanation_scale?: string;
  feature_contributions?: { feature: string; contribution: number }[];
  model_label?: string;
  model_scores_uncalibrated?: Record<string, number>;
  model_findings?: { label: string; notice: string };
  rule_findings?: { tactic: string; phrase: string; source: string }[];
  suspicious_link_strings?: string[];
  notice?: string;
  created_at?: number;
};
export type HistoryItem = {
  id: string;
  analysis_type: "url" | "message" | "screenshot";
  classification: string;
  risk_level: string;
  model_version: string;
  summary: { top_features?: string[]; tactics_detected?: string[] };
  created_at: number;
};
