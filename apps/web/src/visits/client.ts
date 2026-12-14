import type { components } from "../../../../packages/contracts/api";
type Schema = components["schemas"];
export type Slot = Schema["SlotView"];
export type Visit = Schema["VisitView"];
export type Booking = Schema["Booking"];
export type Command =
  | { kind: "book"; body: Booking }
  | { kind: "reschedule"; visit: string; body: Schema["Move"] }
  | { kind: "cancel"; visit: string; body: Schema["Version"] };
export interface Schedule {
  visits(): Promise<Visit[]>;
  slots(): Promise<Slot[]>;
  submit(command: Command, key: string): Promise<Schema["Confirmation"]>;
}
type Request = <T>(
  path: string,
  method?: string,
  data?: unknown,
  headers?: Record<string, string>,
) => Promise<T>;
export function schedule(request: Request): Schedule {
  return {
    visits: () => request("/appointments"),
    slots: () => request("/availability"),
    submit: (cmd, key) =>
      request(
        cmd.kind === "book"
          ? "/appointments"
          : "/appointments/" + cmd.visit + "/" + cmd.kind,
        "POST",
        cmd.body,
        { "Idempotency-Key": key },
      ),
  };
}
