import { useState } from "react";
import {
  Alert,
  Button,
  Checkbox,
  Divider,
  FormControlLabel,
  Paper,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { CalendarDays } from "lucide-react";
import type { Booking, Schedule, Slot } from "./client";
import { useVisits } from "./useVisits";

const local = Intl.DateTimeFormat().resolvedOptions().timeZone;
const zones = [
  ...new Set([
    local,
    "UTC",
    "Asia/Kolkata",
    "America/New_York",
    "America/Los_Angeles",
    "Europe/London",
  ]),
];
export function Visits({ api }: { api: { schedule: Schedule } }) {
  const [zone, setZone] = useState(local);
  const view = useVisits(api.schedule);
  const { busy, data, moving, selected } = view;
  const day = (s: Slot) =>
    new Date(s.starts).toLocaleDateString("en-US", {
      timeZone: zone,
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  const time = (stamp: string) =>
    new Date(stamp).toLocaleTimeString("en-US", {
      timeZone: zone,
      hour: "numeric",
      minute: "2-digit",
      timeZoneName: "short",
    });
  const summary = (s: Slot) =>
    day(s) +
    " - " +
    time(s.starts) +
    " - " +
    time(s.ends) +
    " - " +
    s.display_name;
  return (
    <Stack gap={2}>
      <TextField
        label="Time zone"
        select
        value={zone}
        slotProps={{ select: { native: true } }}
        onChange={(e) => setZone(e.target.value)}
      >
        {zones.map((z) => (
          <option key={z}>{z}</option>
        ))}
      </TextField>
      {busy && <Typography role="status">Checking calendar...</Typography>}
      {view.message && (
        <Alert
          severity="warning"
          action={<Button onClick={() => location.reload()}>Reload</Button>}
        >
          {view.message}
        </Alert>
      )}
      {data && (
        <>
          <Typography variant="h2">Upcoming visits</Typography>
          {!data.visits.length && <Typography>No visits scheduled.</Typography>}
          {data.visits.map((v) => (
            <Paper
              key={v.visit_id}
              variant="outlined"
              sx={{ p: 2, bgcolor: "#F5F8F9" }}
            >
              <Stack gap={1}>
                <Stack direction="row" alignItems="center" gap={1}>
                  <CalendarDays size={20} aria-hidden />
                  <strong>{day(v)}</strong>
                </Stack>
                <Typography>
                  {time(v.starts)} to {time(v.ends)}
                </Typography>
                <Typography>
                  {v.display_name} &middot; {v.purpose}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Demo reminder {v.notify ? "on" : "off"}
                </Typography>
                <Stack direction="row" flexWrap="wrap">
                  <Button disabled={busy} onClick={() => view.reset(v)}>
                    Reschedule
                  </Button>
                  <Button
                    disabled={busy}
                    color="error"
                    onClick={() => {
                      if (window.confirm("Cancel this visit? " + summary(v)))
                        view.cancel(v);
                    }}
                  >
                    Cancel visit
                  </Button>
                </Stack>
              </Stack>
            </Paper>
          ))}
          <Divider />
          <Typography variant="h2" tabIndex={-1} ref={view.alternatives}>
            {moving ? "Alternative times" : "Book a visit"}
          </Typography>
          {view.notice && (
            <Alert
              severity={view.notice.startsWith("This") ? "warning" : "success"}
            >
              {view.notice}
            </Alert>
          )}
          {moving ? (
            <>
              <Typography>
                Moving {moving.purpose} with {moving.display_name}. Your visit
                stays booked until you confirm.
              </Typography>
              <Button disabled={busy} onClick={() => view.reset()}>
                Keep original visit
              </Button>
            </>
          ) : (
            <>
              <TextField
                select
                label="Visit purpose"
                slotProps={{ select: { native: true } }}
                value={view.purpose}
                onChange={(e) =>
                  view.setPurpose(e.target.value as Booking["purpose"])
                }
              >
                <option>Follow-up</option>
                <option>Care planning</option>
              </TextField>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={view.notify}
                    onChange={(e) => view.setNotify(e.target.checked)}
                  />
                }
                label="Enable demo reminder (no messages sent)"
              />
            </>
          )}
          {!data.slots.length && (
            <Alert severity="info">
              No times available. Contact your clinic or check again later.
            </Alert>
          )}
          {data.slots.map((s, i) => (
            <Stack key={s.slot_id} gap={1}>
              {(i === 0 || day(data.slots[i - 1]) !== day(s)) && (
                <strong>{day(s)}</strong>
              )}
              <Button
                variant={
                  selected?.slot_id === s.slot_id ? "contained" : "outlined"
                }
                aria-pressed={selected?.slot_id === s.slot_id}
                disabled={busy}
                onClick={() => view.select(s)}
              >
                {time(s.starts)} to {time(s.ends)} &middot; {s.display_name}
              </Button>
            </Stack>
          ))}
          {selected && (
            <Stack gap={1} role="region" aria-label="Review visit">
              <Typography>
                {moving?.purpose ?? view.purpose} &middot; {summary(selected)}
              </Typography>
              <Button
                variant="contained"
                disabled={busy}
                onClick={view.confirm}
              >
                {moving ? "Confirm new time" : "Confirm booking"}
              </Button>
            </Stack>
          )}
        </>
      )}
    </Stack>
  );
}
