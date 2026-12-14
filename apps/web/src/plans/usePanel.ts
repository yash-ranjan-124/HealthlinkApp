import { useEffect, useState } from "react";
export function usePanel<T>(load: () => Promise<T>) {
  const [data, set] = useState<T>();
  const [version, retry] = useState(0);
  const [error, fail] = useState("");
  const [busy, lock] = useState(false);
  function reload() {
    set(undefined);
    fail("");
    retry((v) => v + 1);
  }
  useEffect(() => {
    let current = true;
    load().then(
      (rows) => {
        if (current) set(rows);
      },
      () => {
        if (current) fail("Unable to load. Check your access and retry.");
      },
    );
    return () => {
      current = false;
    };
  }, [load, version]);
  async function change(action: () => Promise<void>) {
    if (busy) return;
    lock(true);
    try {
      await action();
      reload();
    } catch (e) {
      const status = e instanceof Error && "status" in e ? e.status : 0;
      if (status === 403 || status === 401 || status === 409) set(undefined);
      fail(
        status === 409
          ? "This record changed. Reload before continuing."
          : status === 403 || status === 401
            ? "Access unavailable. Check permissions and sign in again."
            : "Could not confirm the change. Refresh before trying again.",
      );
    } finally {
      lock(false);
    }
  }
  return { data, error, busy, change, reload };
}
