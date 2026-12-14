import type { components } from "../../../../packages/contracts/api";
type S = components["schemas"];
export type Plan = S["ScheduleView"];
export type Proposal = S["ReviewProposal"];
export type Roster = S["CoachPlan"];
export type TodayData = S["TodayView"];
export interface Plans {
  today(): Promise<TodayData>;
  schedule(): Promise<Plan>;
  coach(): Promise<Roster[]>;
  reviews(): Promise<Proposal[]>;
  approve(item: Proposal, rationale: string): Promise<void>;
  report(plan_id: string, result: "taken" | "skipped"): Promise<void>;
  mute(muted: boolean): Promise<void>;
  follow(task: S["TaskInput"], key: string): Promise<void>;
}
type Request = <T>(
  path: string,
  method?: string,
  data?: unknown,
  headers?: Record<string, string>,
) => Promise<T>;
export function plans(request: Request): Plans {
  return {
    today: () => request("/me/today"),
    schedule: () => request("/me/plan"),
    coach: () => request("/coach/plans"),
    reviews: () => request("/reviews"),
    approve: (item, rationale) =>
      request("/care-plans/" + item.plan_id + "/approve", "POST", {
        version: item.version,
        rationale,
      }),
    report: (plan_id, result) =>
      request("/adherence-events", "POST", { plan_id, result }),
    mute: (muted) => request("/me/preferences", "PATCH", { muted }),
    follow: (task, key) =>
      request("/tasks", "POST", task, { "Idempotency-Key": key }),
  };
}
