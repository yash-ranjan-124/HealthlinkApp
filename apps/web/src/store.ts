import {
  configureStore,
  createAsyncThunk,
  createSlice,
} from "@reduxjs/toolkit";
import axios from "axios";
import type { paths } from "../../../packages/contracts/api";
type Ready =
  paths["/health/ready"]["get"]["responses"][200]["content"]["application/json"];
export const check = createAsyncThunk("service/check", async () => {
  const response = await axios.get<Ready>("/health/ready", { timeout: 5000 });
  if (response.data.status !== "ok") throw Error();
});
export type Status = "loading" | "ready" | "error";
const service = createSlice({
  name: "service",
  initialState: { status: "loading" as Status },
  reducers: {},
  extraReducers: (b) =>
    b
      .addCase(check.pending, (s) => {
        s.status = "loading";
      })
      .addCase(check.fulfilled, (s) => {
        s.status = "ready";
      })
      .addCase(check.rejected, (s) => {
        s.status = "error";
      }),
});
export const store = configureStore({ reducer: service.reducer });
