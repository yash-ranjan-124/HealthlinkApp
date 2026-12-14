import type { components } from "../../../../packages/contracts/api";
type Models = components["schemas"];
export type Item = Models["QueueItem"];
export type Reason = Models["Decline"]["reason"];
export type Chart = Models["Chart"];
export type Match = Models["Match"];
export type Progress = Models["Progress"];
export type Action = "accept" | "withdraw" | "decline" | "end";
export interface PatientCare {
  matches(entry: string): Promise<Match[]>;
  history(): Promise<Progress[]>;
  submit(entry: string, coach: string): Promise<void>;
}
export interface CoachCare {
  queue(status: Item["status"], after?: string): Promise<Item[]>;
  chart(key: string): Promise<Chart>;
}
export interface Decisions {
  change(key: string, action: Action, reason?: Reason): Promise<void>;
}
export type CareClient = PatientCare & CoachCare & Decisions;
type Request = <T>(path: string, method?: string, data?: unknown) => Promise<T>;
export function careClient(request: Request): CareClient {
  return {
    matches: (entry) =>
      request("/coach-search", "POST", { condition_id: entry }),
    history: () => request("/care-requests"),
    async submit(entry, coach) {
      await request("/care-requests", "POST", { condition_id: entry, coach });
    },
    queue: (status, after) =>
      request(
        "/assignments?status=" + status + (after ? "&after=" + after : ""),
      ),
    chart: (key) => request("/assignments/" + key + "/chart"),
    change: (key, action, reason) =>
      request(
        (action === "end" ? "/assignments/" : "/care-requests/") +
          key +
          "/" +
          action,
        "POST",
        reason ? { reason } : undefined,
      ),
  };
}
