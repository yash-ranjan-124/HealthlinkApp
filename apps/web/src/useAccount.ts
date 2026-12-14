import { useEffect, useState } from "react";
import type { AccountState, Profile, SessionClient } from "./ports";

export function useAccount(client: SessionClient) {
  const [state, setState] = useState<
    Profile | "checking" | "offline" | "guest"
  >("checking");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    client
      .current(signal)
      .then((profile) => {
        if (!signal.aborted) setState(profile ?? "guest");
      })
      .catch(() => {
        if (!signal.aborted) setState("offline");
      });
    const restore = (event: PageTransitionEvent) => {
      if (event.persisted) location.reload();
    };
    window.addEventListener("pageshow", restore);
    return () => {
      controller.abort();
      window.removeEventListener("pageshow", restore);
    };
  }, [client]);
  async function signOut() {
    if (typeof state !== "object") return;
    try {
      await client.logout(state.csrf);
      location.replace("/start");
    } catch {
      setFailed(true);
    }
  }
  const account: AccountState =
    typeof state === "object" ? state.account : state;
  return { state: account, failed, signOut, retry: () => location.reload() };
}
