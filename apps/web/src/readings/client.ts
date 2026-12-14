import type { components } from "../../../../packages/contracts/api";
type Schema = components["schemas"];
export type Measurement = Schema["Measurement"];
export type Reading = Schema["Reading"];
export type Review = Schema["Alert"];
export type Outcome = Schema["Resolution"]["outcome"];
export interface PatientReadings {
  timeline(days: 7 | 30): Promise<Reading[]>;
  record(body: Measurement, key: string): Promise<string>;
}
export interface CoachReviews {
  alerts(): Promise<Review[]>;
  acknowledge(id: string): Promise<void>;
  resolve(id: string, outcome: Outcome): Promise<void>;
}
type Request = <T>(
  path: string,
  method?: string,
  data?: unknown,
  headers?: Record<string, string>,
) => Promise<T>;
export function monitoring(request: Request): PatientReadings & CoachReviews {
  return {
    timeline: (days) => request("/patients/me/timeline?days=" + days),
    record: (body, key) =>
      request("/patients/me/observations", "POST", body, {
        "Idempotency-Key": key,
      }),
    alerts: () => request("/alerts"),
    acknowledge: (id) => request("/alerts/" + id + "/acknowledge", "POST"),
    resolve: (id, outcome) =>
      request("/alerts/" + id + "/resolve", "POST", { outcome }),
  };
}
