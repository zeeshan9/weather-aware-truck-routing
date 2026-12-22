import type { Plan, PlanRequest } from "./types";

export async function fetchPlan(request: PlanRequest, signal: AbortSignal): Promise<Plan> {
  const response = await fetch("/api/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  const body = await response.json().catch(() => null);
  if (!response.ok || !body) {
    // 429 comes from the server's own throttle, which uses "detail".
    throw new Error(body?.error ?? body?.detail ?? `The server returned ${response.status}.`);
  }
  return body as Plan;
}
