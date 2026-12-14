import type { components } from "../../../../packages/contracts/api";
type Schema = components["schemas"];
export type Thread = Schema["ThreadView"];
export type Item = Schema["MessageView"];
export interface Mailbox {
  seen?(id: string, position: number): Promise<void>;
  list(): Promise<Thread[]>;
  read(id: string, after: number): Promise<Item[]>;
  send(id: string, body: string, key: string): Promise<number>;
  watch(refresh: () => void): () => void;
}
type Request = <T>(
  path: string,
  method?: string,
  data?: unknown,
  headers?: Record<string, string>,
) => Promise<T>;
export function mailbox(request: Request, base: string): Mailbox {
  const path = (id: string) => "/threads/" + id + "/messages";
  return {
    seen: (id, position) =>
      request(path(id).replace("/messages", "/seen/") + position, "POST"),
    list: () => request("/inbox"),
    read: (id, after) => request(path(id) + "?after=" + after),
    send: (id, body, key) =>
      request(path(id), "POST", { body }, { "Idempotency-Key": key }),
    watch(refresh) {
      const stream = new EventSource(base + "/inbox/events");
      stream.onmessage = refresh;
      stream.onerror = () => {
        if (stream.readyState === EventSource.CLOSED) refresh();
      };
      return () => stream.close();
    },
  };
}
