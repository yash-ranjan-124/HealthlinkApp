import type { components } from "../../../../packages/contracts/api";
export type Schema = components["schemas"];
export type Days = 7 | 30;
type Request = <T>(path: string, method?: string, data?: unknown) => Promise<T>;
export type Assist = ReturnType<typeof assist>;
export function assist(request: Request) {
  return {
    choices: () => request<Schema["ShareOption"][]>("/review-shares"),
    share: (id: string, message: string | null) =>
      request<void>("/review-shares/" + id, "PUT", { message }),
    queue: () => request<Schema["ReviewRequest"][]>("/review-queue"),
    manual: (id: string, days: Days) =>
      request<Schema["Evidence"]>("/review-queue/" + id + "?days=" + days),
    generate: (plan_id: string, days: Days) =>
      request<Schema["DraftView"]>("/summaries", "POST", { plan_id, days }),
    decide: (id: string, body: Schema["DraftDecision"]) =>
      request<void>("/summaries/" + id + "/decision", "POST", body),
  };
}
