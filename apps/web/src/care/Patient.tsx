import { useCallback, useState } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import type { Decisions, PatientCare, Match } from "./client";
import type { PeopleClient } from "../people/client";
import { useResource } from "../people/useResource";

export function PatientCarePanel({
  api,
}: {
  api: Pick<PeopleClient, "profile"> & { care: PatientCare & Decisions };
}) {
  const [entry, setEntry] = useState("");
  const load = useCallback(async () => {
    const [profile, history] = await Promise.all([
      api.profile(),
      api.care.history(),
    ]);
    return {
      conditions: profile.conditions,
      history,
      matches: null as Match[] | null,
    };
  }, [api]);
  const { data, run, busy, message } = useResource(load);
  return (
    <Stack gap={2}>
      <Typography variant="h2">Find a coach</Typography>
      {busy && <Typography role="status">Updating requests...</Typography>}
      {message && <Alert severity="warning">{message}</Alert>}
      {data && (
        <>
          {data.conditions.length ? (
            <Stack
              component="form"
              gap={2}
              onSubmit={(e) => {
                e.preventDefault();
                void run(async () => ({
                  ...data,
                  matches: await api.care.matches(entry),
                }));
              }}
            >
              <TextField
                select
                label="Condition"
                value={entry}
                disabled={busy}
                onChange={(e) => {
                  setEntry(e.target.value);
                  void run(async () => ({ ...data, matches: null }));
                }}
                slotProps={{
                  select: { native: true },
                  inputLabel: { shrink: true },
                }}
              >
                <option value="">Select a condition</option>
                {data.conditions.map((c) => (
                  <option key={c.entry_id} value={c.entry_id}>
                    {c.label} ({c.effective})
                  </option>
                ))}
              </TextField>
              <Button
                type="submit"
                disabled={!entry || busy}
                variant="contained"
              >
                Find matches
              </Button>
            </Stack>
          ) : (
            <Button href="/health/history">
              Add a condition to get started
            </Button>
          )}
          {data.matches?.length === 0 && (
            <Alert severity="info">
              No matching coach. Try another condition or contact your clinic.
            </Alert>
          )}
          {data.matches?.map((m) => (
            <Stack key={m.coach} gap={1}>
              <strong>{m.display_name}</strong>
              <span>
                {m.skill} &middot; {m.available ? "Available" : "Unavailable"}
              </span>
              <Button
                variant="outlined"
                disabled={busy || !m.available}
                onClick={() =>
                  void run(async () => {
                    await api.care.submit(entry, m.coach);
                    return load();
                  })
                }
              >
                Request coach
              </Button>
            </Stack>
          ))}
          <Divider />
          <Typography variant="h2">My requests</Typography>
          {!data.history.length && <Typography>No requests yet.</Typography>}
          {data.history.map((r) => (
            <Stack key={r.request_id} gap={1}>
              <strong>{r.display_name}</strong>
              <span>
                {r.skill} &middot; {r.status}
                {r.reason && " - " + r.reason}
              </span>
              {(r.status === "pending" || r.status === "accepted") && (
                <Button
                  disabled={busy}
                  onClick={() => {
                    if (
                      r.status === "accepted" &&
                      !window.confirm(
                        "End this assignment and remove coach access?",
                      )
                    )
                      return;
                    void run(async () => {
                      await api.care.change(
                        r.request_id,
                        r.status === "pending" ? "withdraw" : "end",
                      );
                      return load();
                    });
                  }}
                >
                  {r.status === "pending"
                    ? "Withdraw request"
                    : "End assignment"}
                </Button>
              )}
            </Stack>
          ))}
        </>
      )}
      <Button disabled={busy} onClick={() => void run(load)}>
        Refresh requests
      </Button>
      <Divider />
      <Typography variant="h2">All staff</Typography>
    </Stack>
  );
}
