import { useState, type ReactNode } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { usePanel } from "./usePanel";
import type { Plans, Plan, Proposal, Roster } from "./client";
type Props = { api: { plans: Plans } };
export type Controls = {
  busy: boolean;
  change: (action: () => Promise<void>) => Promise<void>;
};
const date = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
export function Panel<T>({
  load,
  children,
}: {
  load: () => Promise<T>;
  children: (data: T, controls: Controls) => ReactNode;
}) {
  const state = usePanel(load);
  return (
    <Stack gap={2}>
      {state.error && (
        <Alert severity="warning">
          {state.error} <Button onClick={state.reload}>Reload</Button>
        </Alert>
      )}
      {state.data
        ? children(state.data, state)
        : !state.error && <span role="status">Loading...</span>}
    </Stack>
  );
}
function Item({ item }: { item: Plan["items"][number] }) {
  return (
    <Stack gap={0.5}>
      <Typography fontWeight={700}>{item.goal}</Typography>
      <Typography>
        {item.medication} / {date(item.due_at)}
      </Typography>
      <Typography role="status">Reported status: {item.status}</Typography>
    </Stack>
  );
}
function Schedule({ api, summary = false }: Props & { summary?: boolean }) {
  const p = api.plans;
  return (
    <Panel load={p.schedule}>
      {({ items, muted }, { busy, change }) => {
        const due = items.filter(
          (i) =>
            i.status === "unreported" && Date.parse(i.due_at) <= Date.now(),
        );
        if (summary)
          return (
            <Stack gap={1}>
              {!muted && due.length > 0 && (
                <Alert severity="info">
                  {due.length} scheduled items awaiting a report
                </Alert>
              )}
              <Button variant="contained" href="/health/plan">
                View care plan
              </Button>
            </Stack>
          );
        return (
          <>
            <Alert severity="info">
              Synthetic schedule only. Unreported means no entry has been
              recorded.
            </Alert>
            <Button
              disabled={busy}
              onClick={() => change(() => p.mute(!muted))}
            >
              {muted ? "Resume" : "Mute"} Today reminders
            </Button>
            {!items.length && <Typography>No approved plan yet.</Typography>}
            {items.map((item) => (
              <Stack gap={1} key={item.plan_id}>
                <Divider />
                <Item item={item} />
                {due.includes(item) && (
                  <Stack direction="row" gap={1}>
                    {(["taken", "skipped"] as const).map((result) => (
                      <Button
                        variant="outlined"
                        key={result}
                        disabled={busy}
                        onClick={() =>
                          change(() => p.report(item.plan_id, result))
                        }
                      >
                        Mark {result}
                      </Button>
                    ))}
                  </Stack>
                )}
              </Stack>
            ))}
          </>
        );
      }}
    </Panel>
  );
}
export function PatientPlan(props: Props) {
  return <Schedule {...props} />;
}
function Tasks({ tasks }: { tasks: Roster["tasks"] }) {
  return (
    <>
      {tasks.map((t, i) => (
        <Stack key={i}>
          <Typography fontWeight={700}>Follow-up / {date(t.due_at)}</Typography>
          <Typography>{t.note}</Typography>
        </Stack>
      ))}
    </>
  );
}
export function Today({ api }: Props) {
  return (
    <Stack gap={3}>
      <Typography fontWeight={700}>
        {new Date().toLocaleDateString(undefined, { dateStyle: "full" })}
      </Typography>
      <Schedule api={api} summary />
      <Panel load={api.plans.today}>
        {({ latest, visit, unread, tasks }) => (
          <>
            <Tasks tasks={tasks} />
            <Divider />
            <Typography>
              {visit ? "Next visit / " + date(visit) : "No upcoming visit"}
            </Typography>
            <Button href="/visits">Manage visits</Button>
            <Typography>
              {latest
                ? latest.metric +
                  " / " +
                  latest.value +
                  " " +
                  latest.unit +
                  " / " +
                  date(latest.observed_at)
                : "No readings yet"}
            </Typography>
            <Button href="/health/readings">Log reading</Button>
            <Button href="/inbox">Inbox ({unread} unread)</Button>
            {!latest && !visit && !tasks.length && (
              <Button href="/health/history">Set up health history</Button>
            )}
          </>
        )}
      </Panel>
    </Stack>
  );
}
function Review({
  row,
  p,
  controls,
}: {
  row: Proposal;
  p: Plans;
  controls: Controls;
}) {
  const [reason, set] = useState("");
  return (
    <Stack gap={2}>
      <Typography variant="h2">{row.patient_label}</Typography>
      <Typography>Allergies: {row.allergies || "Unknown"}</Typography>
      <Typography>Source: {row.source}</Typography>
      <Divider />
      <Typography>Proposed goal / {row.goal}</Typography>
      <Typography>
        {row.medication} / {date(row.due_at)}
      </Typography>
      <TextField
        label="Review rationale"
        required
        multiline
        value={reason}
        onChange={(e) => set(e.target.value)}
      />
      <Button
        disabled={controls.busy || !row.may_sign || !reason.trim()}
        variant="contained"
        onClick={() => controls.change(() => p.approve(row, reason.trim()))}
      >
        Approve version {row.version}
      </Button>
    </Stack>
  );
}
export function PlanReviews({ api }: Props) {
  return (
    <Stack gap={2}>
      <Alert severity="info">
        Demo proposals only. Approval requires signing permission and a fresh
        MFA sign-in within two minutes.
      </Alert>
      <Panel load={api.plans.reviews}>
        {(rows, controls) =>
          rows.length ? (
            rows.map((row) => (
              <Review
                key={row.plan_id}
                row={row}
                p={api.plans}
                controls={controls}
              />
            ))
          ) : (
            <span role="status">No pending reviews.</span>
          )
        }
      </Panel>
    </Stack>
  );
}
function Follow({
  row,
  p,
  controls,
}: {
  row: Roster;
  p: Plans;
  controls: Controls;
}) {
  const [note, set] = useState("");
  const [when, time] = useState("");
  const [key, renew] = useState(() => crypto.randomUUID());
  return (
    <Stack gap={2}>
      <Typography variant="h2">{row.display_name}</Typography>
      {row.items.map((item) => (
        <Item key={item.plan_id} item={item} />
      ))}
      <Tasks tasks={row.tasks} />
      <TextField
        label="Follow-up note shared with patient"
        multiline
        value={note}
        onChange={(e) => {
          set(e.target.value);
          renew(crypto.randomUUID());
        }}
      />
      <TextField
        label="Due in local time"
        type="datetime-local"
        slotProps={{ inputLabel: { shrink: true } }}
        value={when}
        onChange={(e) => {
          time(e.target.value);
          renew(crypto.randomUUID());
        }}
      />
      <Button
        disabled={
          controls.busy || !note.trim() || !Number.isFinite(Date.parse(when))
        }
        variant="contained"
        onClick={() =>
          controls.change(() =>
            p.follow(
              {
                assignment: row.assignment,
                note: note.trim(),
                due_at: new Date(when).toISOString(),
              },
              key,
            ),
          )
        }
      >
        Create follow-up
      </Button>
      <Divider />
    </Stack>
  );
}
export function CoachPlans({ api }: Props) {
  return (
    <Stack gap={2}>
      <Button href="/coach/alerts">Review alerts</Button>
      <Button href="/coach/queue">Open roster and history</Button>
      <Panel load={api.plans.coach}>
        {(rows, controls) =>
          rows.length ? (
            rows.map((row) => (
              <Follow
                key={row.assignment}
                row={row}
                p={api.plans}
                controls={controls}
              />
            ))
          ) : (
            <span>No assigned patients.</span>
          )
        }
      </Panel>
    </Stack>
  );
}
