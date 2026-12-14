import { useState } from "react";
import {
  Alert,
  Button,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { Panel } from "../plans/Workspaces";
import type { Operations, Props } from "./client";

export function Learn({ api: { ops } }: Props) {
  return (
    <Panel load={ops.feed}>
      {({ personalized, items }, { change, busy }) => (
        <>
          <Button
            variant="outlined"
            disabled={busy}
            onClick={() => change(() => ops.personalize(!personalized))}
          >
            {personalized
              ? "Use general content only"
              : "Include condition matches"}
          </Button>
          {!items.length && (
            <Typography>No approved resources available.</Typography>
          )}
          {items.map((i, index) => (
            <Stack key={index} gap={1}>
              <Typography variant="h2">{i.title}</Typography>
              <Typography>{i.content}</Typography>
              <Typography variant="body2">
                {i.source} / {i.language} / Reviewed{" "}
                {new Date(i.reviewed).toLocaleDateString()}
              </Typography>
              <Typography variant="body2">Why shown: {i.why}</Typography>
              <Divider />
            </Stack>
          ))}
        </>
      )}
    </Panel>
  );
}
function ResponseForm({
  ops,
  path,
  label,
  recipient,
}: {
  ops: Operations;
  path: string;
  label: string;
  recipient: string;
}) {
  const [answer, set] = useState("");
  const [review, preview] = useState(false);
  const [key, renew] = useState(() => crypto.randomUUID());
  const [receipt, confirm] = useState("");
  const [busy, lock] = useState(false);
  const [error, fail] = useState(false);
  const survey = path.includes("surveys");
  async function send() {
    lock(true);
    try {
      confirm(await ops.submit(path, key, answer.trim()));
    } catch {
      fail(true);
    } finally {
      lock(false);
    }
  }
  return (
    <Stack
      component="form"
      gap={1.5}
      onSubmit={(e) => {
        e.preventDefault();
        if (!answer.trim()) {
          e.currentTarget.querySelector("textarea")?.focus();
          return;
        }
        if (review) void send();
        else preview(true);
      }}
    >
      <Typography variant="h2">{label}</Typography>
      <Typography>Recipient: {recipient}</Typography>
      {receipt ? (
        <Alert severity="success">Confirmation ID: {receipt}</Alert>
      ) : (
        <>
          {review ? (
            <Typography>Review your answer: {answer}</Typography>
          ) : (
            <TextField
              required
              select={survey}
              multiline={!survey}
              label={survey ? "How easy was scheduling?" : "Your message"}
              value={answer}
              slotProps={
                survey
                  ? { select: { native: true }, inputLabel: { shrink: true } }
                  : { htmlInput: { maxLength: 1500 } }
              }
              onChange={(e) => {
                set(e.target.value);
                renew(crypto.randomUUID());
                fail(false);
              }}
            >
              {survey
                ? [
                    <option key="" value="">
                      Choose
                    </option>,
                    ...["Easy", "Neutral", "Difficult"].map((a) => (
                      <option key={a}>{a}</option>
                    )),
                  ]
                : undefined}
            </TextField>
          )}
          {survey && <span>{answer ? 1 : 0} of 1 answered</span>}
          {error && (
            <Alert severity="warning">
              Submission unconfirmed. Retry the same answer or check whether
              submissions are open.
            </Alert>
          )}
          {review && (
            <Button
              type="button"
              disabled={busy}
              onClick={() => preview(false)}
            >
              Edit
            </Button>
          )}
          <Button variant="contained" type="submit" disabled={busy}>
            {review ? "Confirm submission" : "Review answer"}
          </Button>
        </>
      )}
    </Stack>
  );
}
export function Surveys({ api: { ops } }: Props) {
  return (
    <Stack gap={3}>
      <Panel load={ops.survey}>
        {(s) =>
          s.survey_open ? (
            <ResponseForm
              ops={ops}
              path="/surveys/v1/responses"
              label="Scheduling survey v1"
              recipient="Clinic survey team"
            />
          ) : (
            <Typography>Survey closed</Typography>
          )
        }
      </Panel>
      <Divider />
      <ResponseForm
        ops={ops}
        path="/feedback"
        label="Care feedback"
        recipient="Authorized feedback reviewers"
      />
      <Divider />
      <ResponseForm
        ops={ops}
        path="/privacy/requests"
        label="Privacy request"
        recipient="Authorized privacy reviewers"
      />
    </Stack>
  );
}
