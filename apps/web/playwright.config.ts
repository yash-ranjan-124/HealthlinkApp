import { defineConfig } from "@playwright/test";
export default defineConfig({
  webServer: {
    command: "vite preview --port 4182",
    url: "http://localhost:4182",
    timeout: 120000,
  },
  use: { baseURL: "http://localhost:4182" },
  workers: 1,
});
