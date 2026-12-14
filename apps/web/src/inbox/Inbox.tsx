import { useEffect, useRef, useState } from "react";
import { Alert, Button, Stack, TextField, Typography } from "@mui/material";
import type { Mailbox, Thread, Item } from "./client";

function denied(e: unknown) {
  return (
    e instanceof Error &&
    "status" in e &&
    (e.status === 403 || e.status === 401)
  );
}
function Conversation({
  box,
  id,
  close,
}: {
  box: Mailbox;
  id: string;
  close: () => void;
}) {
  const [items, setItems] = useState<Item[]>([]);
  const [text, setText] = useState("");
  const [delivery, setDelivery] = useState<{
    status: "Pending" | "Failed" | "Sent";
    key: string;
  }>();
  const cursor = useRef(0);
  const [tick, refresh] = useState(0);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true,
      busy = false;
    async function load() {
      if (busy) return;
      busy = true;
      try {
        while (active) {
          const page = await box.read(id, cursor.current);
          if (!active) return;
          setError(false);
          if (page.length) {
            cursor.current = page[page.length - 1].position;
            void box.seen?.(id, cursor.current).catch(() => {});
            setItems((old) => [
              ...old.filter((i) => i.position < page[0].position),
              ...page,
            ]);
          }
          if (page.length < 50) break;
        }
      } catch (e) {
        if (active) {
          if (denied(e)) close();
          else setError(true);
        }
      } finally {
        busy = false;
      }
    }
    void load();
    const stop = box.watch(load);
    return () => {
      active = false;
      stop();
    };
  }, [box, id, close, tick]);
  async function submit() {
    const key =
      delivery?.status === "Failed" ? delivery.key : crypto.randomUUID();
    setDelivery({ key, status: "Pending" });
    try {
      await box.send(id, text.trim(), key);
      setText("");
      setDelivery({ key, status: "Sent" });
      refresh((v) => v + 1);
    } catch (e) {
      if (denied(e)) close();
      else setDelivery({ key, status: "Failed" });
    }
  }
  return (
    <Stack gap={2}>
      {error && (
        <Alert severity="warning">
          Messages may be out of date.{" "}
          <Button onClick={() => refresh((v) => v + 1)}>Refresh</Button>
        </Alert>
      )}
      <Stack role="log" aria-label="Messages" gap={1}>
        {items.map((m) => (
          <Stack
            key={m.position}
            sx={{
              alignSelf: m.mine ? "end" : "start",
              maxWidth: "92%",
              p: 2,
              borderRadius: 3,
              bgcolor: m.mine ? "#dcf6ef" : "#eef2f7",
            }}
          >
            <Typography variant="caption">
              {m.mine ? "You" : "Care conversation"} -{" "}
              {new Date(m.sent_at).toLocaleString()}
            </Typography>
            <Typography sx={{ whiteSpace: "pre-wrap" }}>{m.body}</Typography>
          </Stack>
        ))}
      </Stack>
      <TextField
        multiline
        minRows={3}
        label="Message"
        value={text}
        disabled={delivery?.status === "Pending"}
        slotProps={{ htmlInput: { maxLength: 2000 } }}
        onChange={(e) => {
          setText(e.target.value);
          setDelivery(undefined);
        }}
      />
      <span role="status">{delivery?.status}</span>
      <Button
        variant="contained"
        disabled={!text.trim() || delivery?.status === "Pending"}
        onClick={submit}
      >
        {delivery?.status === "Failed" ? "Retry" : "Send message"}
      </Button>
    </Stack>
  );
}

export function Inbox({ api }: { api: { inbox: Mailbox } }) {
  const box = api.inbox;
  const [threads, setThreads] = useState<Thread[]>();
  const [selected, select] = useState("");
  const [problem, setProblem] = useState("");
  const [close] = useState(() => () => {
    select("");
    setThreads([]);
    setProblem("Conversation unavailable. Return to your account.");
  });
  useEffect(() => {
    let active = true;
    box.list().then(
      (rows) => {
        if (active) {
          setThreads(rows);
          select(rows[0]?.request_id ?? "");
        }
      },
      (e) => {
        if (active) {
          if (denied(e)) close();
          else setProblem("Inbox unavailable. Reload to try again.");
        }
      },
    );
    return () => {
      active = false;
    };
  }, [box, close]);
  return (
    <Stack gap={3}>
      <Alert severity="info">
        Demo inbox - No monitored hours or guaranteed response. For urgent help,
        call local emergency services.
      </Alert>
      {problem ? (
        <Alert severity="warning">{problem}</Alert>
      ) : !threads ? (
        <span role="status">Loading conversations...</span>
      ) : threads.length === 0 ? (
        <Typography>No active assignments.</Typography>
      ) : (
        <>
          <TextField
            select
            label="Care conversation"
            value={selected}
            onChange={(e) => select(e.target.value)}
            slotProps={{ select: { native: true } }}
          >
            {threads.map((t) => (
              <option key={t.request_id} value={t.request_id}>
                {t.display_name ?? "Care contact"} / {t.skill} -{" "}
                {t.request_id.slice(0, 8)}
              </option>
            ))}
          </TextField>
          <Conversation key={selected} id={selected} box={box} close={close} />
        </>
      )}
    </Stack>
  );
}
