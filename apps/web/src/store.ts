import {
  configureStore,
  createAsyncThunk,
  createSlice,
} from "@reduxjs/toolkit";
import type { ReadinessCheck } from "./ports";
export const check = createAsyncThunk<void, void, { extra: ReadinessCheck }>(
  "service/check",
  (_, { extra, signal }) => extra(signal),
);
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
export function createStore(readiness: ReadinessCheck) {
  return configureStore({
    reducer: service.reducer,
    middleware: (defaults) => defaults({ thunk: { extraArgument: readiness } }),
  });
}
