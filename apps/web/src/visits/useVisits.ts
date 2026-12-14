import { useCallback, useRef, useState } from "react";
import { ClinicError } from "../people/client";
import { useResource } from "../people/useResource";
import type { Schedule, Command, Slot, Visit, Booking } from "./client";

export function useVisits(api: Schedule) {
  const load = useCallback(async () => {
    const [visits, slots] = await Promise.all([api.visits(), api.slots()]);
    return { visits, slots };
  }, [api]);
  const resource = useResource(load);
  const [purpose, setPurpose] = useState<Booking["purpose"]>("Follow-up");
  const [notify, setNotify] = useState(false);
  const [moving, setMoving] = useState<Visit>();
  const [selected, select] = useState<Slot>();
  const [notice, setNotice] = useState("");
  const alternatives = useRef<HTMLHeadingElement>(null);
  const attempt = useRef({ payload: "", key: "" });
  function reset(visit?: Visit) {
    setMoving(visit);
    select(undefined);
    setNotice("");
    if (visit) requestAnimationFrame(() => alternatives.current?.focus());
  }
  function send(command: Command) {
    const payload = JSON.stringify(command);
    if (attempt.current.payload !== payload)
      attempt.current = { payload, key: crypto.randomUUID() };
    setNotice("");
    void resource.run(async () => {
      try {
        await api.submit(command, attempt.current.key);
      } catch (error) {
        if (
          !(error instanceof ClinicError) ||
          ![409, 412].includes(error.status)
        )
          throw error;
        const latest = await load();
        select(undefined);
        if (error.status === 412) {
          setMoving(undefined);
          setNotice("This visit changed. Check your updated calendar.");
        } else {
          const unchanged =
            moving &&
            latest.visits.some(
              (v) =>
                v.visit_id === moving.visit_id && v.version === moving.version,
            );
          if (!unchanged) setMoving(undefined);
          setNotice(
            unchanged
              ? "This time was just booked. Your original visit is still confirmed."
              : "This time is no longer available. Choose another time.",
          );
        }
        requestAnimationFrame(() => alternatives.current?.focus());
        return latest;
      }
      const next = await load();
      attempt.current = { payload: "", key: "" };
      reset();
      setNotice(
        command.kind === "cancel"
          ? "Visit cancelled."
          : command.kind === "book"
            ? "Visit confirmed."
            : "Visit rescheduled.",
      );
      return next;
    });
  }
  function confirm() {
    if (!selected) return;
    send(
      moving
        ? {
            kind: "reschedule",
            visit: moving.visit_id,
            body: { slot_id: selected.slot_id, version: moving.version },
          }
        : {
            kind: "book",
            body: { slot_id: selected.slot_id, purpose, notify },
          },
    );
  }
  return {
    ...resource,
    purpose,
    setPurpose,
    notify,
    setNotify,
    moving,
    selected,
    select,
    notice,
    alternatives,
    reset,
    confirm,
    cancel: (v: Visit) =>
      send({ kind: "cancel", visit: v.visit_id, body: { version: v.version } }),
  };
}
