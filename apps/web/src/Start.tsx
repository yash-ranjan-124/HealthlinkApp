import {
  Alert,
  Button,
  CssBaseline,
  Paper,
  Stack,
  ThemeProvider,
  Typography,
} from "@mui/material";
import { HeartPulse } from "lucide-react";
import type { AccountState } from "./ports";
import { theme } from "./design-system/theme";

type Props = {
  state: AccountState;
  failed: boolean;
  retry: () => void;
  signOut: () => void;
};

export function Start({ state, failed, retry, signOut }: Props) {
  const connected = state === "patient" || state === "staff";
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Stack
        component="main"
        sx={{ maxWidth: 510, mx: "auto", px: 2, py: { xs: 4, sm: 10 } }}
        gap={3}
      >
        <Stack
          direction="row"
          alignItems="center"
          gap={1}
          fontSize={22}
          fontWeight={700}
        >
          <HeartPulse color="#006B60" size={30} />
          Healthlink
        </Stack>
        <Paper
          variant="outlined"
          sx={{ p: { xs: 2, sm: 4 }, borderRadius: "16px" }}
        >
          <Stack gap={2}>
            <Typography variant="h1">
              {connected ? "Account connected" : "Welcome"}
            </Typography>
            {state === "checking" && (
              <Typography role="status">Checking your session...</Typography>
            )}
            {state === "offline" && (
              <>
                <Alert severity="warning">
                  Sign-in is unavailable. You can still explore the synthetic
                  preview.
                </Alert>
                <Button onClick={retry}>Retry</Button>
              </>
            )}
            {state === "guest" && (
              <>
                <Typography>
                  Continue with your identity provider. Use a verified test
                  account only.
                </Typography>
                <Button variant="contained" href="/auth/login">
                  Sign in
                </Button>
                <Button variant="outlined" href="/auth/login?action=register">
                  Create a patient account
                </Button>
                <Typography variant="body2" color="text.secondary">
                  To recover access, choose Forgot password on the next screen.
                  Follow the instructions there to verify your email. Staff
                  registration requires an invitation.
                </Typography>
                <Button href="/auth/login?action=recover">
                  Recover access
                </Button>
              </>
            )}
            {connected && (
              <>
                <Typography>
                  Signed in as {state}. Your clinic permissions are checked when
                  you open a page.
                </Typography>
                <Button href="/inbox">Inbox</Button>
                {state === "patient" ? (
                  <>
                    <Button href="/today">Today</Button>
                    <Button href="/learn">Learn</Button>
                    <Button href="/trials">Trials</Button>
                    <Button href="/surveys">Surveys and feedback</Button>
                    <Button href="/health/plan">Care plan</Button>
                    <Button href="/health/share">Request a review</Button>
                    <Button href="/health/history">Health history</Button>
                    <Button href="/health/readings">My readings</Button>
                    <Button href="/visits">Visits</Button>
                    <Button href="/care-team">Care team</Button>
                  </>
                ) : (
                  <>
                    <Button href="/provider/review">Plan review</Button>
                    <Button href="/provider/queue">Review requests</Button>
                    <Button href="/provider/encounters">Encounters</Button>
                    <Button href="/research/visits">Study visits</Button>
                    <Button href="/research/reports">Study reports</Button>
                    <Button href="/admin/overview">Clinic overview</Button>
                    <Button href="/coach/plans">Patient follow-ups</Button>
                    <Button href="/coach/queue">Coach queue</Button>
                    <Button href="/coach/alerts">Reading reviews</Button>
                    <Button href="/admin/people">People (admins only)</Button>
                  </>
                )}
                {failed && (
                  <Alert severity="error">Sign-out failed. Please retry.</Alert>
                )}
                <Button variant="contained" onClick={signOut}>
                  Sign out
                </Button>
              </>
            )}
          </Stack>
        </Paper>
        <Button href="/">Explore synthetic preview</Button>
      </Stack>
    </ThemeProvider>
  );
}
