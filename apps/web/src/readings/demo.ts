import type { PatientReadings, CoachReviews, Reading, Review } from "./client";
export function demoMonitor(): PatientReadings & CoachReviews {
  const stamp = (hours: number) =>
    new Date(Date.now() - hours * 3600000).toISOString();
  let rows: Reading[] = [68, 67.5, 68.4, 68.2, 67.9, 67].map(
    (value, index) => ({
      reading_id: String(index),
      value,
      unit: "kg",
      metric: "weight",
      observed_at: stamp(12 + index * 24),
      recorded_at: stamp(12 + index * 24),
      source: "manual",
    }),
  );
  let review: Review = {
    event_id: "example",
    display_name: "Alex Demo",
    assignment: "one",
    metric: "weight",
    value: 68,
    unit: "kg",
    source: "manual",
    observed_at: stamp(27),
    rule: "synthetic-review-all-v1",
    due_at: stamp(3),
    overdue: true,
    acknowledged_at: null,
    resolved_at: null,
    outcome: null,
  };
  return {
    timeline: async (days) =>
      rows.filter((r) => r.observed_at >= stamp(days * 24)),
    async record(body, key) {
      rows = [
        { ...body, reading_id: key, recorded_at: stamp(0) },
        ...rows.filter(
          (r) => r.reading_id !== body.replaces && r.reading_id !== key,
        ),
      ];
      return key;
    },
    alerts: async () => [review],
    async acknowledge() {
      review = { ...review, overdue: false, acknowledged_at: stamp(0) };
    },
    async resolve(_, outcome) {
      review = { ...review, resolved_at: stamp(0), outcome };
    },
  };
}
