import { useEffect, useState, useRef } from "react";
import { ClinicError } from "./client";

export function useResource<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T>();
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(true);
  const lock = useRef(false);
  async function run(
    task: () => Promise<T>,
    success = "",
    conflict?: (latest: T) => void,
  ) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setMessage("");
    try {
      setData(await task());
      setMessage(success);
    } catch (e) {
      const code = e instanceof ClinicError ? e.status : 0;
      if (code === 401 || code === 403) {
        setData(undefined);
        if (code === 401) location.replace("/start");
        else setMessage("Access denied. Return to your account.");
        return;
      }
      if (code === 412 && conflict) {
        try {
          conflict(await load());
          return;
        } catch {
          setData(undefined);
        }
      }
      setMessage(
        code === 409
          ? "This entry already exists. Reload to see the current list."
          : code === 422
            ? "Check the fields and try again."
            : "Unable to confirm the request. Reload to check the current state.",
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  useEffect(() => {
    void run(load);
    const restore = (event: PageTransitionEvent) => {
      if (event.persisted) location.reload();
    };
    window.addEventListener("pageshow", restore);
    return () => window.removeEventListener("pageshow", restore);
  }, [load]);
  return { data, busy, message, run };
}
