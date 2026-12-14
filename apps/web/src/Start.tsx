import { useEffect, useState } from "react";
import axios from "axios";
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
import type { components } from "../../../packages/contracts/api";
import { theme } from "./design-system/theme";

type Profile = components["schemas"]["Profile"];

export function Start() {
  const [state, setState] = useState<
    Profile | "checking" | "offline" | "guest"
  >("checking");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const { data } = await axios.get<Profile>("/me", { timeout: 5000 });
        if (active)
          setState(
            data.csrf && ["patient", "staff"].includes(data.account)
              ? data
              : "offline",
          );
      } catch (error) {
        if (active)
          setState(
            axios.isAxiosError(error) && error.response?.status === 401
              ? "guest"
              : "offline",
          );
      }
    };
    check();
    const restore = (event: PageTransitionEvent) => {
      if (event.persisted) location.reload();
    };
    window.addEventListener("pageshow", restore);
    return () => {
      active = false;
      window.removeEventListener("pageshow", restore);
    };
  }, []);
  async function signOut(profile: Profile) {
    try {
      const response = await axios.post("/auth/logout", null, {
        headers: { "X-CSRF-Token": profile.csrf },
        timeout: 5000,
      });
      if (response.status !== 204) throw Error();
      location.replace("/start");
    } catch {
      setFailed(true);
    }
  }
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
              {typeof state === "object" ? "Account connected" : "Welcome"}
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
                <Button onClick={() => location.reload()}>Retry</Button>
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
            {typeof state === "object" && (
              <>
                <Typography>
                  Signed in as {state.account}. No clinic access has been
                  granted.
                </Typography>
                {failed && (
                  <Alert severity="error">Sign-out failed. Please retry.</Alert>
                )}
                <Button variant="contained" onClick={() => signOut(state)}>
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
