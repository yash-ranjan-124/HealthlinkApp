import { useCallback, useRef, useState } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import type { PatientReadings, Measurement, Reading } from "./client";
import type { PatientCare } from "../care/client";
import { useResource } from "../people/useResource";
import { Trend } from "./Trend";

function localNow() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
export function Readings({
  api,
}: {
  api: { monitor: PatientReadings; care: Pick<PatientCare, "history"> };
}) {
  const [metric, setMetric] = useState<Measurement["metric"]>("weight");
  const [days, setDays] = useState<7 | 30>(7);
  const [editing, setEditing] = useState<Reading>();
  const pending = useRef({ payload: "", key: "" });
  const field = useRef<HTMLInputElement>(null);
  const load = useCallback(
    async () => ({
      rows: await api.monitor.timeline(30),
      assignments: (await api.care.history()).filter(
        (r) => r.status === "accepted",
      ),
    }),
    [api],
  );
  const { data, busy, message, run } = useResource(load);
  const unit = metric === "weight" ? "kg" : "bpm";
  const rows =
    data?.rows.filter(
      (r) =>
        r.metric === metric &&
        Date.parse(r.observed_at) >= Date.now() - days * 86400000,
    ) ?? [];
  return (
    <Stack gap={2}>
      <Alert severity="info">
        Synthetic demo only. Private unless you select a coach. No live
        monitoring.
      </Alert>
      {busy && <Typography role="status">Updating readings...</Typography>}
      {message && (
        <Alert severity={message === "Reading saved." ? "success" : "warning"}>
          {message}
        </Alert>
      )}
      {data && (
        <>
          <Stack
            component="form"
            key={editing?.reading_id ?? metric}
            gap={2}
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const values = new FormData(form);
              const payload: Measurement = {
                metric,
                unit,
                value: Number(values.get("value")),
                source:
                  editing?.source ??
                  (values.get("source") as Measurement["source"]),
                observed_at:
                  editing?.observed_at ??
                  new Date(String(values.get("time"))).toISOString(),
                assignment: editing
                  ? editing.assignment
                  : String(values.get("assignment") || "") || null,
                replaces: editing?.reading_id ?? null,
              };
              const encoded = JSON.stringify(payload);
              if (pending.current.payload !== encoded)
                pending.current = {
                  key: crypto.randomUUID(),
                  payload: encoded,
                };
              void run(async () => {
                await api.monitor.record(payload, pending.current.key);
                const next = await load();
                form.reset();
                setEditing(undefined);
                setDays(30);
                pending.current = { key: "", payload: "" };
                return next;
              }, "Reading saved.");
            }}
          >
            <Typography variant="h2">
              {editing ? "Correct reading" : "New reading"}
            </Typography>
            <TextField
              select
              label="Metric"
              disabled={busy || !!editing}
              value={metric}
              onChange={(e) =>
                setMetric(e.target.value as Measurement["metric"])
              }
              slotProps={{ select: { native: true } }}
            >
              <option value="weight">Weight</option>
              <option value="pulse">Pulse</option>
            </TextField>
            <TextField
              required
              inputRef={field}
              type="number"
              name="value"
              label={"Value (" + unit + ")"}
              defaultValue={editing?.value}
              slotProps={{ htmlInput: { min: 0.001, step: "any" } }}
            />
            {editing ? (
              <Typography>
                Original time: {new Date(editing.observed_at).toLocaleString()}.
                Source and sharing stay unchanged. The original is preserved.
              </Typography>
            ) : (
              <>
                <TextField
                  label="Measured at (local time)"
                  type="datetime-local"
                  name="time"
                  required
                  defaultValue={localNow()}
                  slotProps={{
                    inputLabel: { shrink: true },
                    htmlInput: { max: localNow() },
                  }}
                />
                <TextField
                  label="Source"
                  name="source"
                  select
                  defaultValue="manual"
                  slotProps={{ select: { native: true } }}
                >
                  <option value="manual">Manual</option>
                  <option value="device">Device</option>
                </TextField>
                <TextField
                  label="Share with"
                  name="assignment"
                  select
                  defaultValue=""
                  slotProps={{
                    select: { native: true },
                    inputLabel: { shrink: true },
                  }}
                >
                  <option value="">Only me</option>
                  {data.assignments.map((a) => (
                    <option key={a.request_id} value={a.request_id}>
                      {a.display_name} - {a.skill}
                    </option>
                  ))}
                </TextField>
              </>
            )}
            <Button type="submit" variant="contained" disabled={busy}>
              {editing ? "Save correction" : "Save reading"}
            </Button>
            {editing && (
              <Button disabled={busy} onClick={() => setEditing(undefined)}>
                Cancel correction
              </Button>
            )}
          </Stack>
          <Divider />
          <Stack direction="row" gap={1}>
            {([7, 30] as const).map((n) => (
              <Button
                key={n}
                aria-pressed={days === n}
                variant={days === n ? "outlined" : "text"}
                onClick={() => setDays(n)}
              >
                {n} days
              </Button>
            ))}
          </Stack>
          <Trend rows={rows} days={days} />
          {rows.map((row) => (
            <Stack key={row.reading_id} gap={0.5}>
              <strong>
                {row.value} {row.unit} {row.replaces ? "(corrected)" : ""}
              </strong>
              <Typography color="text.secondary">
                {new Date(row.observed_at).toLocaleString()} &middot;{" "}
                {row.source} &middot; {row.assignment ? "Shared" : "Private"}
              </Typography>
              <Button
                disabled={busy}
                onClick={() => {
                  setEditing(row);
                  requestAnimationFrame(() => field.current?.focus());
                }}
              >
                Correct reading
              </Button>
            </Stack>
          ))}
        </>
      )}
      <Button disabled={busy} onClick={() => void run(load)}>
        Refresh readings
      </Button>
    </Stack>
  );
}
