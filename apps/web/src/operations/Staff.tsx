import { useCallback, useState } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { Panel, type Controls } from "../plans/Workspaces";
import type { S, Operations, Props } from "./client";
const date = (d: string) => new Date(d).toLocaleString();

export function Overview({ api: { ops } }: Props) {
  const [days, set] = useState(7);
  const [key, renew] = useState(() => crypto.randomUUID());
  const load = useCallback(() => ops.metrics(days), [days, ops]);
  return (
    <Stack gap={2}>
      <TextField
        select
        slotProps={{ select: { native: true } }}
        value={days}
        label="Audit window"
        onChange={(e) => {
          set(Number(e.target.value));
          renew(crypto.randomUUID());
        }}
      >
        <option value={7}>7 days</option>
        <option value={30}>30 days</option>
      </TextField>
      <Panel key={days} load={load}>
        {(m, { busy, change }) => (
          <>
            <Typography>API reachable / Snapshot {date(m.as_of)}</Typography>
            <Typography>
              Oldest pending event: {m.oldest ? date(m.oldest) : "Queue empty"}
            </Typography>
            <Typography variant="h2">
              Active members: {m.cohort ?? "Suppressed"}
            </Typography>
            <Typography>
              Counts below five are hidden. Reports expire after 15 minutes.
            </Typography>
            <Button
              variant="contained"
              disabled={busy}
              onClick={() =>
                change(async () => {
                  await ops.report(days, key);
                  renew(crypto.randomUUID());
                })
              }
            >
              Create membership report
            </Button>
            {m.reports.map((r) => (
              <Button
                key={r.report_id}
                href={ops.download(r.report_id)}
                disabled={Date.parse(r.created) + 900000 <= Date.now()}
              >
                Download CSV / {date(r.created)}
              </Button>
            ))}
            <Button
              disabled={busy}
              onClick={() =>
                change(() =>
                  ops.settings({
                    ...m.settings,
                    survey_open: !m.settings.survey_open,
                  }),
                )
              }
            >
              {m.settings.survey_open ? "Close" : "Open"} survey
            </Button>
            <Button href="/admin/feedback">Feedback queue</Button>
            <Button href="/admin/privacy">Privacy cases</Button>
            <Typography variant="h2">Recent audit activity</Typography>
            {m.recent.map((a, i) => (
              <Typography key={i}>
                {date(a.occurred_at)} / {a.action} /{" "}
                {a.allowed ? "Allowed" : "Denied"}
              </Typography>
            ))}
          </>
        )}
      </Panel>
    </Stack>
  );
}
export function FeedbackQueue({ api: { ops } }: Props) {
  return (
    <Panel load={ops.feedback}>
      {(rows) =>
        rows.length
          ? rows.map((r) => (
              <Stack key={r.receipt}>
                <Typography>{r.answer}</Typography>
                <Divider />
              </Stack>
            ))
          : "No feedback."
      }
    </Panel>
  );
}
function Case({
  row,
  ops,
  c,
}: {
  row: S["PrivacyCase"];
  ops: Operations;
  c: Controls;
}) {
  const [evidence, set] = useState("");
  const actions: S["Action"]["state"][] =
    row.state === "resolved"
      ? []
      : row.state === "assigned"
        ? row.mine
          ? ["resolved", "escalated"]
          : []
        : ["assigned"];
  return (
    <Stack gap={1}>
      <Typography variant="h2">
        {row.state} / {row.receipt.slice(0, 8)}
      </Typography>
      <Typography>{row.answer}</Typography>
      <Typography>
        {row.state !== "resolved" && Date.parse(row.due) < Date.now()
          ? "Overdue"
          : "Due"}{" "}
        {date(row.due)}
      </Typography>
      {row.history.map((a) => (
        <Typography key={a.version}>
          {a.state} / {date(a.created)} / {a.owner} / {a.evidence}
        </Typography>
      ))}
      {actions.length > 0 && (
        <TextField
          label="Review evidence"
          value={evidence}
          onChange={(e) => set(e.target.value)}
        />
      )}
      {actions.map((state) => (
        <Button
          key={state}
          disabled={c.busy || !evidence.trim()}
          onClick={() =>
            c.change(() =>
              ops.decide(row.receipt, {
                state,
                evidence,
                version: row.version,
              }),
            )
          }
        >
          {state === "assigned"
            ? "Assign to me"
            : state === "resolved"
              ? "Resolve"
              : "Escalate"}
        </Button>
      ))}
      <Divider />
    </Stack>
  );
}
export function Privacy({ api: { ops } }: Props) {
  return (
    <Panel load={ops.cases}>
      {(rows, c) =>
        rows.length
          ? rows.map((row) => (
              <Case key={row.receipt} row={row} ops={ops} c={c} />
            ))
          : "No cases."
      }
    </Panel>
  );
}
function Encounter({
  row,
  ops,
  c,
}: {
  row: S["EncounterView"];
  ops: Operations;
  c: Controls;
}) {
  const [fields, set] = useState({
    note: row.note ?? "",
    outcome: row.outcome ?? "",
    referral: row.referral ?? "",
    feedback: row.feedback ?? "",
    draft: row.draft ?? "",
  });
  return (
    <Stack gap={2}>
      <Typography variant="h2">
        {row.patient_label} / {row.plan_id.slice(0, 8)}
      </Typography>
      <Alert severity="info">
        Draft only. Signing and delivery are disabled.
      </Alert>
      {(["note", "outcome", "referral", "feedback", "draft"] as const).map(
        (k) => (
          <TextField
            key={k}
            multiline
            label={k === "draft" ? "Treatment order draft" : k}
            required={k === "note" || k === "outcome"}
            value={fields[k]}
            onChange={(e) => set({ ...fields, [k]: e.target.value })}
          />
        ),
      )}
      <Button
        variant="contained"
        disabled={c.busy || !fields.note.trim() || !fields.outcome.trim()}
        onClick={() =>
          c.change(() =>
            ops.save({
              ...fields,
              plan_id: row.plan_id,
              version: row.version,
              plan_version: row.plan_version,
            }),
          )
        }
      >
        Save encounter
      </Button>
      <Typography>Saved version {row.version}</Typography>
    </Stack>
  );
}
export function Encounters({ api: { ops } }: Props) {
  return (
    <Panel load={ops.encounters}>
      {(rows, c) =>
        rows.length
          ? rows.map((row) => (
              <Encounter key={row.plan_id} row={row} ops={ops} c={c} />
            ))
          : "No approved plans available."
      }
    </Panel>
  );
}
