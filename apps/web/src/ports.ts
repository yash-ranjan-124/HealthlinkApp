import type { components } from "../../../packages/contracts/api";

export type Profile = components["schemas"]["Profile"];
export type AccountState =
  Profile["account"] | "checking" | "guest" | "offline";

export interface SessionClient {
  current(signal: AbortSignal): Promise<Profile | null>;
  logout(csrf: string): Promise<void>;
}

export type ReadinessCheck = (signal: AbortSignal) => Promise<void>;
