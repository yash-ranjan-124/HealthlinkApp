import { assist, type Assist } from "../assist/client";
import { research, type Research } from "../research/client";
import { operations, type Operations } from "../operations/client";
import { plans, type Plans } from "../plans/client";
import { mailbox, type Mailbox } from "../inbox/client";
import { schedule, type Schedule } from "../visits/client";
import { monitoring } from "../readings/client";
import { careClient, type CareClient } from "../care/client";
import axios from "axios";
import type { components } from "../../../../packages/contracts/api";
import type { SessionClient } from "../ports";
type Schema = components["schemas"];
export type Profile = Schema["ProfileView"];
export type Staff = Schema["Staff"];
export type Invite = Schema["Invite"];
export type Invitation = Schema["InvitationView"];
export type Edit = Schema["Edit"];
export type Condition = Schema["Condition"];

export class ClinicError extends Error {
  constructor(public status: number) {
    super("Clinic request failed");
  }
}
export interface PeopleClient {
  assist: Assist;
  research: Research;
  ops: Operations;
  plans: Plans;
  inbox: Mailbox;
  schedule: Schedule;
  monitor: ReturnType<typeof monitoring>;
  care: CareClient;
  profile(): Promise<Profile>;
  save(input: Edit, version: number): Promise<Profile>;
  append(input: Condition, key: string): Promise<Profile>;
  directory(): Promise<Staff[]>;
  invitations(): Promise<Invitation[]>;
  invite(input: Invite): Promise<void>;
  revoke(key: string): Promise<void>;
}
export function peopleClient(sessions: SessionClient): PeopleClient {
  const clinic =
    import.meta.env.VITE_CLINIC_ID || "00000000-0000-4000-8000-000000000001";
  const http = axios.create({
    baseURL: "/api/v1/clinics/" + clinic,
    timeout: 5000,
  });
  let csrf = "";
  async function request<T>(
    path: string,
    method = "GET",
    data?: unknown,
    headers: Record<string, string> = {},
  ): Promise<T> {
    try {
      if (!csrf) {
        const me = await sessions.current(new AbortController().signal);
        if (!me) throw new ClinicError(401);
        csrf = me.csrf;
      }
      return (
        await http.request<T>({
          url: path,
          method,
          data,
          headers: { ...headers, "X-CSRF-Token": csrf },
        })
      ).data;
    } catch (e) {
      if (e instanceof ClinicError) throw e;
      throw new ClinicError(
        axios.isAxiosError(e) ? (e.response?.status ?? 0) : 0,
      );
    }
  }
  return {
    care: careClient(request),
    monitor: monitoring(request),
    assist: assist(request),
    research: research(request, http.defaults.baseURL!),
    ops: operations(request, http.defaults.baseURL!),
    plans: plans(request),
    inbox: mailbox(request, http.defaults.baseURL!),
    schedule: schedule(request),
    profile: () => request("/me/profile"),
    save: (input, version) =>
      request("/me/profile", "PATCH", input, {
        "If-Match": '"' + version + '"',
      }),
    append: (input, key) =>
      request("/me/conditions", "POST", input, { "Idempotency-Key": key }),
    directory: () => request("/staff"),
    invitations: () => request("/admin/invitations"),
    invite: (input) => request("/admin/invitations", "POST", input),
    revoke: (key) => request("/admin/invitations/" + key, "DELETE"),
  };
}
