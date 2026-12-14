import { useState } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { Panel, type Controls } from "../plans/Workspaces";
import type { Change, Research, Study } from "./client";

type Props = { api: { research: Research } };
const labels: Record<Change["action"], string> = {
  authorize: "Record research authorization (30 days)",
  consent: "Record informed consent",
  withdraw: "Withdraw from study",
  screen: "Record eligibility evidence",
  enroll: "Approve enrollment",
  activate: "Start participation",
  schedule: "Schedule visit",
  safety: "Log safety escalation",
  deviation: "Log deviation",
  complete: "Complete study",
  discontinue: "Discontinue participation",
};
const date = (v: string) => new Date(v).toLocaleString();
type Row = { r: Study; box: Research; c: Controls };
function Actions({ r, box, c }: Row) {
  const [action, choose] = useState<Change["action"]>();
  const [evidence, note] = useState("");
  const [criterion, select] = useState<Change["criterion"]>("unknown");
  const [when, time] = useState("");
  if (!action)
    return (
      <Stack gap={1}>
        {r.actions.map((k) => (
          <Button
            key={k}
            disabled={c.busy}
            variant="outlined"
            onClick={() => choose(k as Change["action"])}
          >
            {labels[k as Change["action"]]}
          </Button>
        ))}
      </Stack>
    );
  const scheduled = action === "schedule";
  const valid = !scheduled || Date.parse(when) > Date.now();
  return (
    <Stack gap={2}>
      <Typography fontWeight={700}>
        {labels[action]} / Protocol {r.protocol}
      </Typography>
      {action === "screen" && (
        <TextField
          label="Protocol criterion"
          select
          slotProps={{ select: { native: true } }}
          value={criterion}
          onChange={(e) => select(e.target.value as Change["criterion"])}
        >
          {["unknown", "met", "unmet"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </TextField>
      )}
      {scheduled && (
        <TextField
          type="datetime-local"
          label="Future visit (local time)"
          slotProps={{ inputLabel: { shrink: true } }}
          value={when}
          onChange={(e) => time(e.target.value)}
        />
      )}
      {action === "withdraw" ? (
        <Alert severity="warning">
          Withdrawal closes this record and cancels the pending visit. Prior
          records are retained.
        </Alert>
      ) : (
        <TextField
          multiline
          label="Synthetic evidence or external reference"
          value={evidence}
          onChange={(e) => note(e.target.value)}
          slotProps={{ htmlInput: { maxLength: 500 } }}
        />
      )}
      <Button
        variant="contained"
        disabled={
          c.busy || !valid || (action !== "withdraw" && !evidence.trim())
        }
        onClick={() =>
          c.change(() =>
            box.transition(r.enrollment_id!, {
              action,
              protocol: r.protocol,
              version: r.version,
              criterion,
              evidence:
                action === "withdraw" ? "Participant withdrawal" : evidence,
              visit: scheduled ? new Date(when).toISOString() : null,
            }),
          )
        }
      >
        Confirm {action}
      </Button>
      <Button
        onClick={() => {
          choose(undefined);
          note("");
          select("unknown");
          time("");
        }}
      >
        Cancel
      </Button>
    </Stack>
  );
}
function Card({ r, box, c, patient }: Row & { patient: boolean }) {
  return (
    <Stack gap={1.5}>
      <Typography variant="h2">{r.title}</Typography>
      <Typography>
        {r.site} / {r.registry} / Protocol {r.protocol}
      </Typography>
      {patient && (
        <>
          <Typography>
            {r.sponsor} / {r.phase} / {r.conditions}
          </Typography>
          <Typography>
            Registry status: {r.status}. Source updated {r.source_date}. Synced{" "}
            {date(r.synced)}.
          </Typography>
          <Typography sx={{ whiteSpace: "pre-wrap" }}>
            Eligibility: {r.eligibility}
          </Typography>
          <Typography>Site and withdrawal contact: {r.contact}</Typography>
          {!r.available && (
            <Alert severity="warning">
              Verify availability with the site. New interest is paused.
            </Alert>
          )}
        </>
      )}
      {!r.enrollment_id ? (
        <Button
          variant="contained"
          disabled={c.busy || !r.available}
          onClick={() =>
            c.change(async () => {
              await box.interest(r.site_id);
            })
          }
        >
          Express interest
        </Button>
      ) : (
        <>
          <Typography role="status" fontWeight={700}>
            {r.stage === "interest" ? "Interest received" : r.stage} /{" "}
            {r.enrollment_id.slice(0, 8)}
          </Typography>
          <Typography>
            Consent: {r.consent ? "Current" : "Pending"} / Authorization:{" "}
            {r.authorized ? "Current" : "Inactive"}
          </Typography>
          {r.visit && <Typography>Study visit: {date(r.visit)}</Typography>}
          {!patient && (
            <>
              <Typography>
                Criterion: {r.criterion} / {r.eligibility}
              </Typography>
              {r.events.map((e) => (
                <Typography variant="body2" key={e.version}>
                  {date(e.created)} / v{e.protocol} / {e.action} / {e.evidence}
                  {e.recipient && " / Assigned investigator " + e.recipient}
                </Typography>
              ))}
            </>
          )}
          <Typography>{r.reason}</Typography>
          <Actions r={r} box={box} c={c} />
        </>
      )}
      <Divider />
    </Stack>
  );
}
function Board({ box, patient }: { box: Research; patient: boolean }) {
  const [filter, set] = useState("");
  return (
    <Stack gap={2}>
      <Alert severity="info">
        Synthetic pilot only. External approvals remain authoritative. No
        messages or emergency notifications are sent.
      </Alert>
      {patient && (
        <TextField
          label="Filter by condition on this device"
          value={filter}
          onChange={(e) => set(e.target.value)}
        />
      )}
      <Panel load={patient ? box.catalog : box.visits}>
        {(rows, c) => {
          const shown = rows.filter(
            (r) =>
              r.enrollment_id ||
              r.conditions.toLowerCase().includes(filter.trim().toLowerCase()),
          );
          return shown.length ? (
            shown.map((r) => (
              <Card
                key={r.enrollment_id ?? r.site_id}
                r={r}
                box={box}
                c={c}
                patient={patient}
              />
            ))
          ) : (
            <Typography>
              {patient
                ? "No matching studies."
                : "No participant records with current site delegation."}
            </Typography>
          );
        }}
      </Panel>
    </Stack>
  );
}
export function Trials({ api }: Props) {
  return <Board box={api.research} patient />;
}
export function StudyVisits({ api }: Props) {
  return <Board box={api.research} patient={false} />;
}
export function StudyReports({ api: { research } }: Props) {
  return (
    <Panel load={research.totals}>
      {(rows) =>
        rows.length ? (
          <>
            <Typography>
              Active or enrolled with current approvals. Counts below five are
              hidden.
            </Typography>
            {rows.map((r) => (
              <Typography key={r.site_id}>
                Site {r.site_id} / {r.total ?? "Suppressed"}
              </Typography>
            ))}
            <Button href={research.exportUrl}>Download aggregate CSV</Button>
          </>
        ) : (
          "No aggregate delegation."
        )
      }
    </Panel>
  );
}
