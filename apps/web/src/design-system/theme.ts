import { createTheme } from "@mui/material/styles";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-700.css";
export const theme = createTheme({
  palette: {
    primary: { main: "#006B60", dark: "#005649" },
    text: { primary: "#102F43", secondary: "#486171" },
    background: { default: "#F5F8F9" },
    success: { main: "#126447" },
    warning: { main: "#894509" },
    error: { main: "#A02832" },
  },
  typography: {
    fontFamily: "Inter, system-ui, sans-serif",
    h1: { fontSize: "2rem", lineHeight: 1.25, fontWeight: 700 },
    h2: { fontSize: "1.375rem", lineHeight: "1.875rem", fontWeight: 700 },
  },
  shape: { borderRadius: 10 },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        "body :focus-visible,body .Mui-focusVisible": {
          outline: "3px solid #1859B6 !important",
          outlineOffset: 2,
        },
        "@media(prefers-reduced-motion: reduce)": {
          "*": { transition: "none !important" },
        },
      },
    },
    MuiButton: {
      styleOverrides: {
        root: {
          textTransform: "none",
          minHeight: 44,
          minWidth: 44,
          fontWeight: 700,
        },
      },
    },
  },
});
