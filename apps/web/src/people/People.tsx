import { ShareReview, Queue, Draft } from "../assist/Review";
import { Trials, StudyVisits, StudyReports } from "../research/Studies";
import { Learn, Surveys } from "../operations/Patient";
import {
  Privacy,
  FeedbackQueue,
  Overview,
  Encounters,
} from "../operations/Staff";
import {
  Today,
  PatientPlan,
  PlanReviews,
  CoachPlans,
} from "../plans/Workspaces";
import { Inbox } from "../inbox/Inbox";
import { Visits } from "../visits/Visits";
import { Readings } from "../readings/Readings";
import { Reviews } from "../readings/Reviews";
import { CoachQueue } from "../care/Coach";
import { PatientCarePanel } from "../care/Patient";
import { useRef, useState } from "react";
import {
  Alert,
  Button,
  CssBaseline,
  Divider,
  Paper,
  Stack,
  TextField,
  ThemeProvider,
  Typography,
} from "@mui/material";
import { HeartPulse } from "lucide-react";
import { theme } from "../design-system/theme";
import type { PeopleClient, Profile, Invite } from "./client";
import { useResource } from "./useResource";
type Props = { api: PeopleClient };
function Feedback({ busy, message }: { busy: boolean; message: string }) {
  if (busy) return <Typography role="status">Working...</Typography>;
  return message ? (
    <Alert
      severity={message.endsWith("saved.") ? "success" : "warning"}
      action={<Button onClick={() => location.reload()}>Reload</Button>}
    >
      {message}
    </Alert>
  ) : null;
}
function History({ api }: Props) {
  const resource = useResource(api.profile);
  const { data, busy, run } = resource;
  const [latest, setLatest] = useState<Profile>();
  const key = useRef("");
  return (
    <Stack gap={3}>
      <Feedback {...resource} />
      {data && (
        <>
          <Stack
            component="form"
            gap={2}
            onSubmit={(e) => {
              e.preventDefault();
              const values = new FormData(e.currentTarget);
              const fields = {
                display_name: String(values.get("name")).trim(),
                language: String(values.get("language")).trim(),
              };
              void run(
                async () => {
                  const saved = await api.save(
                    fields,
                    (latest ?? data).version,
                  );
                  setLatest(undefined);
                  return saved;
                },
                "Profile saved.",
                setLatest,
              );
            }}
          >
            <Typography variant="h2">My profile</Typography>
            <TextField
              required
              name="name"
              label="Display name"
              defaultValue={data.display_name}
              slotProps={{ htmlInput: { maxLength: 80, pattern: ".*\\S.*" } }}
            />
            <TextField
              required
              name="language"
              label="Preferred language"
              defaultValue={data.language}
              slotProps={{ htmlInput: { maxLength: 40, pattern: ".*\\S.*" } }}
            />
            {latest && (
              <Alert severity="warning">
                Another edit was saved. Current name: {latest.display_name}.
                Current language: {latest.language}. Compare with your edits
                above before confirming.
                <Button onClick={() => location.reload()}>
                  Use current profile
                </Button>
              </Alert>
            )}
            <Button disabled={busy} type="submit" variant="contained">
              {latest ? "Confirm my edits" : "Save profile"}
            </Button>
          </Stack>
          <Divider />
          <Typography variant="h2">Condition history</Typography>
          {data.conditions.length === 0 && (
            <Typography color="text.secondary">
              No conditions recorded.
            </Typography>
          )}
          {data.conditions.map((c) => (
            <Stack key={c.entry_id}>
              <strong>{c.label}</strong>
              <Typography color="text.secondary">
                {c.source} &middot; Effective {c.effective}
              </Typography>
            </Stack>
          ))}
          <Stack
            component="form"
            gap={2}
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const values = new FormData(form);
              key.current ||= crypto.randomUUID();
              void run(async () => {
                const result = await api.append(
                  {
                    label: String(values.get("label")).trim(),
                    effective: String(values.get("date")),
                  },
                  key.current,
                );
                key.current = "";
                form.reset();
                return result;
              }, "Condition saved.");
            }}
          >
            <TextField
              label="Condition"
              required
              name="label"
              slotProps={{ htmlInput: { maxLength: 90 } }}
            />
            <TextField
              label="Effective date"
              required
              name="date"
              type="date"
              slotProps={{
                inputLabel: { shrink: true },
                htmlInput: { max: new Date().toISOString().slice(0, 10) },
              }}
            />
            <Button
              variant="outlined"
              type="submit"
              disabled={busy || !!latest}
            >
              Add condition
            </Button>
          </Stack>
        </>
      )}
    </Stack>
  );
}
function Directory({ api }: Props) {
  const resource = useResource(api.directory);
  const [term, setTerm] = useState("");
  const results = resource.data?.filter((s) =>
    [s.display_name, s.kind, s.specialty]
      .join(" ")
      .toLowerCase()
      .includes(term.trim().toLowerCase()),
  );
  return (
    <Stack gap={2}>
      <PatientCarePanel api={api} />
      <TextField
        label="Search name, role or specialty"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
      />
      <Feedback {...resource} />
      {results?.length === 0 && (
        <Alert severity="info">
          No matching staff. Contact your clinic for help.
          {term && <Button onClick={() => setTerm("")}>Clear filters</Button>}
        </Alert>
      )}
      {results?.map((s) => (
        <Paper variant="outlined" sx={{ p: 2 }} key={s.actor + s.kind}>
          <Typography variant="h2">{s.display_name}</Typography>
          <Typography>
            {s.kind} &middot; {s.specialty}
          </Typography>
          <Typography color="text.secondary">
            {s.available ? "Available" : "Currently unavailable"}
          </Typography>
        </Paper>
      ))}
    </Stack>
  );
}
function Invitations({ api }: Props) {
  const resource = useResource(api.invitations);
  const { data, busy, run } = resource;
  return (
    <Stack gap={2}>
      <Alert severity="info">
        Synthetic invitations expire in seven days. No email is sent and no
        access is granted.
      </Alert>
      <Feedback {...resource} />
      {data && (
        <>
          <Stack
            component="form"
            gap={2}
            onSubmit={(e) => {
              e.preventDefault();
              const form = e.currentTarget;
              const values = new FormData(form);
              void run(async () => {
                await api.invite({
                  email: String(values.get("email")),
                  kind: values.get("kind") as Invite["kind"],
                });
                form.reset();
                return api.invitations();
              }, "Invitation saved.");
            }}
          >
            <TextField required name="email" type="email" label="Test email" />
            <TextField
              select
              label="Staff role"
              name="kind"
              defaultValue="coach"
              slotProps={{ select: { native: true } }}
            >
              {["coach", "provider", "research"].map((r) => (
                <option key={r}>{r}</option>
              ))}
            </TextField>
            <Button type="submit" variant="contained" disabled={busy}>
              Create invitation
            </Button>
          </Stack>
          <Typography variant="h2">Invitations</Typography>
          {!data.length && <Typography>No invitations yet.</Typography>}
          {data.map((i) => (
            <Stack key={i.invite_id}>
              <strong>{i.email}</strong>
              <Typography>
                {i.kind} &middot;{" "}
                {i.revoked
                  ? "Revoked"
                  : Date.parse(i.expires_at) <= Date.now()
                    ? "Expired"
                    : "Expires " + new Date(i.expires_at).toLocaleDateString()}
              </Typography>
              {!i.revoked && (
                <Button
                  disabled={busy}
                  onClick={() =>
                    void run(async () => {
                      await api.revoke(i.invite_id);
                      return api.invitations();
                    }, "Revocation saved.")
                  }
                >
                  Revoke invitation
                </Button>
              )}
            </Stack>
          ))}
        </>
      )}
    </Stack>
  );
}
export const pages = {
  "/health/share": { title: "Request a review", View: ShareReview },
  "/provider/queue": { title: "Review requests", View: Queue },
  "/provider/review/:id/draft": { title: "Evidence review", View: Draft },
  "/trials": { title: "Trials", View: Trials },
  "/research/visits": { title: "Study visits", View: StudyVisits },
  "/research/reports": { title: "Study reports", View: StudyReports },
  "/learn": { title: "Learn", View: Learn },
  "/surveys": { title: "Surveys and feedback", View: Surveys },
  "/admin/overview": { title: "Clinic overview", View: Overview },
  "/admin/privacy": { title: "Privacy cases", View: Privacy },
  "/admin/feedback": { title: "Feedback queue", View: FeedbackQueue },
  "/provider/encounters": { title: "Encounters", View: Encounters },
  "/today": { title: "Today", View: Today },
  "/health/plan": { title: "Care plan", View: PatientPlan },
  "/provider/review": { title: "Plan review", View: PlanReviews },
  "/coach/plans": { title: "Patient follow-ups", View: CoachPlans },
  "/inbox": { title: "Inbox", View: Inbox },
  "/visits": { title: "Visits", View: Visits },
  "/health/readings": { title: "My readings", View: Readings },
  "/coach/alerts": { title: "Reading reviews", View: Reviews },
  "/coach/queue": { title: "Coach queue", View: CoachQueue },
  "/health/history": { title: "Health history", View: History },
  "/care-team": { title: "Care team", View: Directory },
  "/admin/people": { title: "People", View: Invitations },
};
export function People({ api, path }: Props & { path: keyof typeof pages }) {
  const { title, View } = pages[path];
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Stack
        component="main"
        sx={{
          maxWidth: 700,
          mx: "auto",
          p: { xs: 2, sm: 4 },
          overflowWrap: "anywhere",
        }}
        gap={3}
      >
        <Stack direction="row" alignItems="center" gap={1} fontWeight={700}>
          <HeartPulse color="#006B60" />
          Healthlink
          <Button sx={{ ml: "auto" }} href="/start">
            Account
          </Button>
        </Stack>
        <Typography variant="h1">{title}</Typography>
        <Paper
          variant="outlined"
          sx={{ p: { xs: 2, sm: 3 }, borderRadius: "16px" }}
        >
          <View api={api} />
        </Paper>
      </Stack>
    </ThemeProvider>
  );
}
