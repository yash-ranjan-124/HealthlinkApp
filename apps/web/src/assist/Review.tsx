import { useState, useCallback } from "react";
import {
  Alert,
  Button,
  Stack,
  TextField,
  Typography,
  Divider,
  Paper,
} from "@mui/material";
import { Panel, type Controls } from "../plans/Workspaces";
import type { Assist, Schema, Days } from "./client";
type Props = { api: { assist: Assist } };
const date = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    timeZone: "UTC",
    timeZoneName: "short",
  });

function RequestForm({
  box,
  row,
  c,
}: {
  box: Assist;
  row: Schema["ShareOption"];
  c: Controls;
}) {
  const [message, set] = useState("");
  return (
    <Stack gap={2}>
      <Typography variant="h2">{row.goal}</Typography>
      <Typography>
        Plan provider: {row.display_name ?? row.provider} / Plan{" "}
        {row.plan_id.slice(0, 8)}
      </Typography>
      {row.expires && Date.parse(row.expires) > Date.now() ? (
        <>
          <Alert severity="success">Shared until {date(row.expires)}</Alert>
          <Button
            disabled={c.busy}
            onClick={() => c.change(() => box.share(row.plan_id, null))}
          >
            Revoke sharing
          </Button>
        </>
      ) : (
        <>
          <TextField
            label="Message for review"
            value={message}
            multiline
            minRows={2}
            onChange={(e) => set(e.target.value)}
            slotProps={{ htmlInput: { maxLength: 1000 } }}
          />
          <Button
            variant="contained"
            disabled={c.busy || !message.trim()}
            onClick={() =>
              c.change(() => box.share(row.plan_id, message.trim()))
            }
          >
            Share for 24 hours
          </Button>
        </>
      )}
      <Divider />
    </Stack>
  );
}
export function ShareReview({ api: { assist } }: Props) {
  return (
    <Stack gap={2}>
      <Alert severity="info">
        Synthetic pilot only. Sharing gives your plan provider access to this
        message, the last 30 UTC days of readings including new entries, and
        this plan's adherence for assisted review. No emergency monitoring.
        Draft history is retained.
      </Alert>
      <Panel load={assist.choices}>
        {(rows, c) =>
          rows.length
            ? rows.map((row) => (
                <RequestForm key={row.plan_id} row={row} box={assist} c={c} />
              ))
            : "No approved care plans."
        }
      </Panel>
    </Stack>
  );
}
export function Queue({ api: { assist } }: Props) {
  return (
    <Panel load={assist.queue}>
      {(rows) =>
        rows.length
          ? rows.map((r) => (
              <Stack key={r.plan_id}>
                <Typography fontWeight={700}>
                  {r.patient_label} / {r.plan_id.slice(0, 8)}
                </Typography>
                <Typography>Shared until {date(r.expires)}</Typography>
                <Button href={"/provider/review/" + r.plan_id + "/draft"}>
                  Review readings
                </Button>
              </Stack>
            ))
          : "No active review requests."
      }
    </Panel>
  );
}
function Trend({ t, days }: { t: Schema["Trend"]; days: Days }) {
  return (
    <Paper variant="outlined" sx={{ p: 2, borderRadius: 3 }}>
      <Typography fontWeight={700}>
        {t.metric} / {t.unit}
      </Typography>
      <Typography>
        {t.count} readings. {t.days_without_data} of {days} days without data.
      </Typography>
      {t.change !== null && (
        <Typography>
          Change from first to latest: {t.change} {t.unit}
        </Typography>
      )}
      {(t.count === 1 ? [t.latest] : [t.first, t.latest]).map(
        (p) =>
          p && (
            <Stack
              id={"reading-" + p.reading_id}
              key={p.reading_id}
              sx={{ mt: 1 }}
            >
              <Typography>
                {p.value} {p.unit} / {date(p.observed_at)}
              </Typography>
              <Typography variant="caption">Reading {p.reading_id}</Typography>
            </Stack>
          ),
      )}
    </Paper>
  );
}
function Sources({ data: d }: { data: Schema["Evidence"] }) {
  return (
    <>
      <Typography variant="h2">{d.patient_label}</Typography>
      <Typography>Original message: {d.message}</Typography>
      <Typography>
        From {date(d.start)} / Last review:{" "}
        {d.last_review ? date(d.last_review) : "None"}
      </Typography>
      {d.trends.map((t) => (
        <Trend key={t.metric} t={t} days={d.days} />
      ))}
      <Typography>Current goal: {d.goal}</Typography>
      <Typography>
        Scheduled {date(d.due)} / {d.adherence}
      </Typography>
      <Typography variant="caption">
        Plan {d.plan_id} / version {d.plan_version}
      </Typography>
      {d.education && (
        <Stack>
          <Typography fontWeight={700}>
            General education / {d.education.title}
          </Typography>
          <Typography>{d.education.content}</Typography>
          <Typography variant="caption">
            {d.education.source} / {date(d.education.reviewed)} /{" "}
            {d.education.resource_id}
          </Typography>
        </Stack>
      )}
    </>
  );
}
function Workspace({
  box,
  manual,
  c,
}: {
  box: Assist;
  manual: Schema["Evidence"];
  c: Controls;
}) {
  const [draft, set] = useState<Schema["DraftView"]>();
  const [edit, write] = useState("");
  const [error, fail] = useState("");
  const [busy, lock] = useState(false);
  const [closed, hide] = useState(false);
  async function generate() {
    lock(true);
    try {
      const result = await box.generate(manual.plan_id, manual.days as Days);
      set(result);
      write(result.reply ?? "");
      fail("");
    } catch (e) {
      const status = e instanceof Error && "status" in e ? e.status : 0;
      if ([401, 403, 409].includes(Number(status))) hide(true);
      fail(
        status === 422
          ? "Insufficient evidence. Continue manual review."
          : "Drafting unavailable. Manual review remains available.",
      );
    } finally {
      lock(false);
    }
  }
  if (closed)
    return (
      <Alert severity="warning">
        Access or evidence changed. Return to the review queue.
      </Alert>
    );
  return (
    <Stack gap={2}>
      {draft && (
        <Alert severity="info">
          Proposed summary / {draft.model}. Verify the cited evidence before
          deciding.
        </Alert>
      )}
      {draft && (
        <Stack gap={1}>
          <Typography variant="h2">Review summary</Typography>
          {draft.evidence.trends
            .filter((t) => t.latest)
            .map((t) => (
              <Typography key={t.metric}>
                Over {draft.evidence.days} days, {t.count} {t.metric} readings
                were recorded. The latest was {t.latest?.value} {t.unit} on{" "}
                {date(t.latest!.observed_at)}.{" "}
                <a href={"#reading-" + t.latest?.reading_id}>View source</a>
              </Typography>
            ))}
        </Stack>
      )}
      <Sources data={draft?.evidence ?? manual} />
      {error && <Alert severity="warning">{error}</Alert>}
      {draft ? (
        <>
          <Divider />
          <Typography>Suggested category: {draft.category}</Typography>
          <Typography>
            Translation: {draft.translation ?? "Manual translation required"}
          </Typography>
          <Typography>Goal for discussion: {draft.evidence.goal}</Typography>
          <TextField
            label="Reviewer note or edited reply"
            multiline
            minRows={2}
            slotProps={{ htmlInput: { maxLength: 2000 } }}
            value={edit}
            onChange={(e) => write(e.target.value)}
          />
          <Typography>
            Decisions are internal. Nothing is sent or written to the care plan.
          </Typography>
          {(["approved", "rejected"] as const).map((decision) => (
            <Button
              key={decision}
              variant={decision === "approved" ? "contained" : "outlined"}
              disabled={!edit.trim() || c.busy}
              onClick={() =>
                c.change(() =>
                  box.decide(draft.draft_id, { decision, edit: edit.trim() }),
                )
              }
            >
              {decision === "approved" ? "Approve draft" : "Reject draft"}
            </Button>
          ))}
        </>
      ) : (
        <Button variant="contained" disabled={busy} onClick={generate}>
          Generate cited draft
        </Button>
      )}
    </Stack>
  );
}
export function Draft({ api: { assist } }: Props) {
  const id = location.pathname.split("/")[3];
  const [days, set] = useState<Days>(7);
  const load = useCallback(() => assist.manual(id, days), [assist, id, days]);
  return (
    <Stack gap={2}>
      <Button href="/provider/queue">Back to review queue</Button>
      <Alert severity="info">
        Synthetic review only. Check the original message independently.
        Suggestions do not triage or route alerts.
      </Alert>
      <TextField
        label="Review window"
        select
        value={days}
        slotProps={{ select: { native: true } }}
        onChange={(e) => set(Number(e.target.value) as Days)}
      >
        <option value={7}>7 days</option>
        <option value={30}>30 days</option>
      </TextField>
      <Panel key={days} load={load}>
        {(manual, c) => <Workspace box={assist} manual={manual} c={c} />}
      </Panel>
    </Stack>
  );
}
