import { useCallback, useState } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import type {
  Action,
  Chart,
  CoachCare,
  Decisions,
  Item,
  Reason,
} from "./client";
import { useResource } from "../people/useResource";

type Api = CoachCare & Decisions;
function Pending({
  row,
  disabled,
  change,
}: {
  row: Item;
  disabled: boolean;
  change: (action: Action, reason?: Reason) => void;
}) {
  const [reason, setReason] = useState<Reason | "">("");
  return (
    <Stack gap={1}>
      <strong>
        Request received {new Date(row.created_at).toLocaleString()}
      </strong>
      <Typography color="text.secondary">
        Patient details are hidden until acceptance.
      </Typography>
      <Button
        variant="contained"
        disabled={disabled}
        onClick={() => change("accept")}
      >
        Accept request
      </Button>
      <TextField
        label="Decline reason"
        select
        slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
        value={reason}
        onChange={(e) => setReason(e.target.value as Reason)}
      >
        <option value="">Choose a reason</option>
        {["At capacity", "Schedule conflict", "Outside my scope"].map((s) => (
          <option key={s}>{s}</option>
        ))}
      </TextField>
      <Button
        disabled={!reason || disabled}
        onClick={() => reason && change("decline", reason)}
      >
        Decline request
      </Button>
    </Stack>
  );
}
export function CoachQueue({ api }: { api: { care: Api } }) {
  const care = api.care;
  const [term, setTerm] = useState("");
  const load = useCallback(async () => {
    const [pending, active] = await Promise.all([
      care.queue("pending"),
      care.queue("accepted"),
    ]);
    return {
      pending,
      active,
      chart: null as null | { key: string; value: Chart },
    };
  }, [care]);
  const { data, busy, message, run } = useResource(load);
  const change = (key: string, action: Action, reason?: Reason) =>
    void run(async () => {
      await care.change(key, action, reason);
      return load();
    });
  const filtered = data?.active.filter((r) =>
    (r.display_name || "Patient").toLowerCase().includes(term.toLowerCase()),
  );
  function more(group: "active" | "pending") {
    if (!data) return;
    const rows = data[group];
    if (!rows.length || rows.length % 25) return;
    return (
      <Button
        disabled={busy}
        onClick={() =>
          void run(async () => {
            const next = await care.queue(
              group === "active" ? "accepted" : "pending",
              rows[rows.length - 1].request_id,
            );
            return { ...data, [group]: [...rows, ...next], chart: null };
          })
        }
      >
        Load more {group}
      </Button>
    );
  }
  return (
    <Stack gap={2}>
      <Button disabled={busy} onClick={() => void run(load)}>
        Refresh queue
      </Button>
      {busy && <Typography role="status">Checking access...</Typography>}
      {message && <Alert severity="warning">{message}</Alert>}
      {data && (
        <>
          <Typography variant="h2">Pending requests</Typography>
          {!data.pending.length && (
            <Typography>No requests waiting.</Typography>
          )}
          {data.pending.map((r) => (
            <Pending
              key={r.request_id}
              row={r}
              disabled={busy}
              change={(a, reason) => change(r.request_id, a, reason)}
            />
          ))}
          {more("pending")}
          <Divider />
          <Typography variant="h2">My roster</Typography>
          {!data.active.length ? (
            <Typography>Accept a request to start your roster.</Typography>
          ) : (
            <TextField
              label="Filter loaded patients"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
            />
          )}
          {!!data.active.length && !filtered?.length && (
            <Button onClick={() => setTerm("")}>Clear filter</Button>
          )}
          {filtered?.map((r) => (
            <Stack gap={1} key={r.request_id}>
              <strong>{r.display_name || "Patient"}</strong>
              <Button
                variant="outlined"
                disabled={busy}
                onClick={() =>
                  void run(async () => ({
                    ...data,
                    chart: {
                      key: r.request_id,
                      value: await care.chart(r.request_id),
                    },
                  }))
                }
              >
                View chart
              </Button>
              {!busy && !message && data.chart?.key === r.request_id && (
                <Stack gap={1} role="region" aria-label="Assigned condition">
                  <Typography>
                    {data.chart.value.label} &middot; {data.chart.value.source}
                  </Typography>
                  <Typography>
                    Effective {data.chart.value.effective}
                  </Typography>
                  <Typography>
                    Language: {data.chart.value.language || "Not provided"}
                  </Typography>
                </Stack>
              )}
              <Button
                color="error"
                disabled={busy}
                onClick={() => {
                  if (window.confirm("End assignment and remove chart access?"))
                    change(r.request_id, "end");
                }}
              >
                End assignment
              </Button>
            </Stack>
          ))}
          {more("active")}
        </>
      )}
    </Stack>
  );
}
