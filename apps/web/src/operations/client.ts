import type { components } from "../../../../packages/contracts/api";
export type S = components["schemas"];
type Request = <T>(
  path: string,
  method?: string,
  data?: unknown,
  headers?: Record<string, string>,
) => Promise<T>;
export type Operations = ReturnType<typeof operations>;
export type Props = { api: { ops: Operations } };
export function operations(request: Request, base: string) {
  const post = (path: string, key: string, data?: unknown) =>
    request<string>(path, "POST", data, { "Idempotency-Key": key });
  return {
    feed: () => request<S["Feed"]>("/feed"),
    personalize: (personalized: boolean) =>
      request<void>("/feed", "PATCH", { personalized }),
    survey: () => request<S["Settings"]>("/surveys/v1"),
    submit: (path: string, key: string, answer: string) =>
      post(path, key, { answer }),
    cases: () => request<S["PrivacyCase"][]>("/privacy/requests"),
    decide: (id: string, body: S["Action"]) =>
      request<void>("/privacy/requests/" + id, "POST", body),
    feedback: () => request<S["Feedback"][]>("/feedback"),
    metrics: (days: number) =>
      request<S["Metrics"]>("/admin/metrics?days=" + days),
    settings: (body: S["Settings"]) =>
      request<void>("/admin/settings", "PATCH", body),
    report: (days: number, key: string) => post("/reports?days=" + days, key),
    download: (id: string) => base + "/reports/" + id,
    encounters: () => request<S["EncounterView"][]>("/encounters"),
    save: (body: S["EncounterInput"]) =>
      request<void>("/encounters", "POST", body),
  };
}
