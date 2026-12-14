import axios from "axios";
import type { paths } from "../../../packages/contracts/api";
import type { Profile, ReadinessCheck, SessionClient } from "./ports";

const http = axios.create({ timeout: 5000 });
type Ready =
  paths["/health/ready"]["get"]["responses"][200]["content"]["application/json"];

export const checkReadiness: ReadinessCheck = async (signal) => {
  const { data } = await http.get<Ready>("/health/ready", { signal });
  if (data.status !== "ok") throw Error("Service unavailable");
};

export const sessions: SessionClient = {
  async current(signal) {
    const { data, status } = await http.get<Profile>("/me", {
      signal,
      validateStatus: (code) => code === 200 || code === 401,
    });
    if (status === 401) return null;
    if (
      typeof data.csrf !== "string" ||
      !data.csrf ||
      !["patient", "staff"].includes(data.account)
    )
      throw Error("Invalid profile");
    return data;
  },
  async logout(csrf) {
    await http.post("/auth/logout", null, {
      headers: { "X-CSRF-Token": csrf },
      validateStatus: (code) => code === 204,
    });
  },
};
