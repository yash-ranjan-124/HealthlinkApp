import type { Schedule, Slot, Visit } from "./client";
export function demoSchedule(): Schedule {
  const slots: Slot[] = Array.from({ length: 6 }, (_, i) => {
    const date = new Date();
    date.setDate(date.getDate() + 1 + Math.floor(i / 2));
    date.setHours(10 + 4 * (i % 2), 0, 0, 0);
    return {
      slot_id: String(i),
      starts: date.toISOString(),
      ends: new Date(+date + 1800000).toISOString(),
      display_name: i % 2 ? "Sam Lee" : "Jordan Reed",
    };
  });
  let visits: Visit[] = [
    {
      ...slots[0],
      visit_id: "initial",
      version: 1,
      purpose: "Follow-up",
      notify: true,
    },
  ];
  return {
    slots: async () =>
      slots.filter((s) => !visits.some((v) => v.slot_id === s.slot_id)),
    visits: async () => visits,
    async submit(cmd) {
      if (cmd.kind === "cancel") {
        visits = visits.filter((v) => v.visit_id !== cmd.visit);
        return { visit_id: cmd.visit, version: cmd.body.version + 1 };
      }
      const slot = slots.find((s) => s.slot_id === cmd.body.slot_id)!;
      const visit =
        cmd.kind === "book"
          ? { ...slot, ...cmd.body, visit_id: crypto.randomUUID(), version: 1 }
          : {
              ...visits.find((v) => v.visit_id === cmd.visit)!,
              ...slot,
              version: cmd.body.version + 1,
            };
      visits = [...visits.filter((v) => v.visit_id !== visit.visit_id), visit];
      return { visit_id: visit.visit_id, version: visit.version };
    },
  };
}
