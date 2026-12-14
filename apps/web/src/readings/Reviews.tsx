import { Alert, Button, Paper, Stack, Typography } from "@mui/material";
import type { CoachReviews } from "./client";
import { useResource } from "../people/useResource";
export function Reviews({ api }: { api: { monitor: CoachReviews } }) {
  const { data, busy, message, run } = useResource(api.monitor.alerts);
  return (
    <Stack gap={2}>
      <Alert severity="info">
        Synthetic review queue. Every shared reading creates a task.
        Acknowledging keeps the task open.
      </Alert>
      <Button
        variant="outlined"
        disabled={busy}
        onClick={() => void run(api.monitor.alerts)}
      >
        Refresh reviews
      </Button>
      {busy && <Typography role="status">Checking access...</Typography>}
      {message && <Alert severity="warning">{message}</Alert>}
      {data?.length === 0 && (
        <Typography>No shared readings to review.</Typography>
      )}
      {data?.map((r) => (
        <Paper variant="outlined" sx={{ p: 2 }} key={r.event_id}>
          <Stack gap={1}>
            <Typography variant="h2">
              {r.display_name || "Assigned patient"}
            </Typography>
            <strong>
              {r.metric} &middot; {r.value} {r.unit}
            </strong>
            <Typography>
              {r.source} &middot; {new Date(r.observed_at).toLocaleString()}
            </Typography>
            {r.overdue && (
              <Alert severity="warning">Acknowledgement overdue</Alert>
            )}
            {r.resolved_at ? (
              <Typography>Resolved: {r.outcome}</Typography>
            ) : r.acknowledged_at ? (
              <>
                <Typography>
                  Acknowledged &middot; Awaiting resolution
                </Typography>
                {(["Reviewed", "Follow-up requested"] as const).map(
                  (outcome) => (
                    <Button
                      key={outcome}
                      disabled={busy}
                      variant="outlined"
                      onClick={() =>
                        void run(async () => {
                          await api.monitor.resolve(r.event_id, outcome);
                          return api.monitor.alerts();
                        })
                      }
                    >
                      Resolve: {outcome}
                    </Button>
                  ),
                )}
              </>
            ) : (
              <>
                <Typography>
                  Due {new Date(r.due_at).toLocaleString()}
                </Typography>
                <Button
                  variant="contained"
                  disabled={busy}
                  onClick={() =>
                    void run(async () => {
                      await api.monitor.acknowledge(r.event_id);
                      return api.monitor.alerts();
                    })
                  }
                >
                  Acknowledge
                </Button>
              </>
            )}
          </Stack>
        </Paper>
      ))}
    </Stack>
  );
}
