import { useState } from "react";
import {
  Box,
  Button,
  CssBaseline,
  Paper,
  Stack,
  TextField,
  ThemeProvider,
  Typography,
  Alert,
} from "@mui/material";
import {
  HeartPulse,
  House,
  Activity,
  CalendarDays,
  Mail,
  Menu,
  Layers,
  Users,
  Settings,
  ClipboardList,
} from "lucide-react";
import { theme } from "./design-system/theme";
import type { Status } from "./store";
const sections = {
  Patient: ["Today", "Health", "Visits", "Inbox", "More"],
  Coach: ["Queue", "Patients", "Calendar", "Inbox", "Resources"],
  Provider: ["Review", "Patients", "Calendar", "Inbox", "Research"],
  Admin: [
    "Overview",
    "People",
    "Access",
    "Trials",
    "Reports",
    "Settings",
    "Audit",
  ],
  Research: ["Studies", "Screening", "Visits", "Exceptions"],
};
const more = ["Care team", "Learn", "Trials", "Surveys", "Profile"];
const icons = [
  House,
  Activity,
  CalendarDays,
  Mail,
  Menu,
  Settings,
  ClipboardList,
];
type Role = keyof typeof sections;
export function Shell({
  status,
  retry,
  initialRole = "Patient",
}: {
  status: Status | "denied";
  retry: () => void;
  initialRole?: Role;
}) {
  const [role, setRole] = useState<Role>(initialRole);
  const [clinic, setClinic] = useState("East");
  const [page, setPage] = useState(sections[role][0]);
  const denied = status === "denied";
  const items = sections[role];
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ maxWidth: 1440, mx: "auto" }}>
        <Stack
          component="header"
          direction="row"
          alignItems="center"
          flexWrap="wrap"
          gap={2}
          sx={{
            p: { xs: 2, sm: 3 },
            bgcolor: "white",
            borderBottom: "1px solid #dae5e7",
          }}
        >
          <Stack
            direction="row"
            gap={1}
            alignItems="center"
            mr="auto"
            fontWeight={700}
            fontSize={22}
          >
            <HeartPulse color="#006B60" size={30} />
            Healthlink
          </Stack>
          <Typography color="text.secondary" variant="body2">
            Synthetic preview
          </Typography>
          <Stack
            direction="row"
            gap={1}
            sx={{ width: { xs: "100%", sm: 320 } }}
          >
            <TextField
              fullWidth
              select
              slotProps={{ select: { native: true } }}
              label="Clinic"
              value={clinic}
              onChange={(e) => {
                setClinic(e.target.value);
                setPage(items[0]);
              }}
            >
              {["East", "West"].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </TextField>
            <TextField
              fullWidth
              select
              slotProps={{ select: { native: true } }}
              label="Role"
              value={role}
              onChange={(e) => {
                const next = e.target.value as Role;
                setRole(next);
                setPage(sections[next][0]);
              }}
            >
              {Object.keys(sections).map((r) => (
                <option key={r}>{r}</option>
              ))}
            </TextField>
          </Stack>
        </Stack>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: {
              xs: "1fr",
              sm: "112px 1fr",
              lg: "240px 1fr",
            },
          }}
        >
          <Stack
            component="nav"
            aria-label="Workspace"
            sx={{
              position: { xs: "fixed", sm: "static" },
              bottom: 0,
              left: 0,
              right: 0,
              zIndex: 1,
              overflowX: "auto",
              bgcolor: "white",
              flexDirection: { xs: "row", sm: "column" },
              p: { xs: 0.5, sm: 1, lg: 2 },
              gap: { sm: 1 },
              minHeight: { sm: "calc(100vh - 106px)" },
            }}
          >
            {items.map((item, i) => {
              const Icon =
                role === "Patient"
                  ? icons[i]
                  : [
                      Layers,
                      Users,
                      CalendarDays,
                      Mail,
                      Menu,
                      Settings,
                      ClipboardList,
                    ][i];
              const active =
                item === page ||
                (role === "Patient" && item === "More" && more.includes(page));
              return (
                <Button
                  key={item}
                  aria-current={active ? "page" : undefined}
                  onClick={() => setPage(item)}
                  sx={{
                    p: 1,
                    gap: 0.5,
                    flexDirection: { xs: "column", lg: "row" },
                    justifyContent: { lg: "flex-start" },
                    flex: { xs: "1 0 auto", sm: "none" },
                    fontSize: { xs: "0.75rem", sm: "0.875rem" },
                    color: active ? "primary.main" : "text.secondary",
                    bgcolor: active ? "#E1F3EF" : "transparent",
                  }}
                >
                  <Icon size={20} aria-hidden />
                  {item}
                </Button>
              );
            })}
          </Stack>
          <Stack
            component="main"
            key={clinic + role + page}
            gap={3}
            sx={{
              p: { xs: 2, sm: 3, lg: 4 },
              pb: { xs: 13, sm: 4 },
              width: "100%",
              maxWidth: 1120,
              minWidth: 0,
            }}
          >
            <Typography component="h1" variant="h1" aria-live="polite">
              {page}
            </Typography>
            {denied ? (
              <Alert severity="warning">Access unavailable</Alert>
            ) : status === "error" ? (
              <Alert
                severity="error"
                action={<Button onClick={retry}>Retry</Button>}
              >
                Service unavailable
              </Alert>
            ) : (
              <Paper
                variant="outlined"
                sx={{ borderRadius: "16px", p: 3, minHeight: 180 }}
              >
                {status === "loading" ? (
                  <Typography role="status">Connecting...</Typography>
                ) : page === "More" ? (
                  <Stack alignItems="start">
                    {more.map((name) => (
                      <Button key={name} onClick={() => setPage(name)}>
                        {name}
                      </Button>
                    ))}
                  </Stack>
                ) : (
                  <>
                    <Typography variant="h2">No data yet</Typography>
                    <Typography mt={1} color="text.secondary">
                      This preview has no records for {clinic} clinic.
                    </Typography>
                    <Button href="/start" sx={{ mt: 2 }}>
                      Account sign-in
                    </Button>
                  </>
                )}
              </Paper>
            )}
          </Stack>
        </Box>
      </Box>
    </ThemeProvider>
  );
}
