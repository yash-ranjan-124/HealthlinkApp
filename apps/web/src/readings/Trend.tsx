import { Stack, Typography } from "@mui/material";
import type { Reading } from "./client";
export function Trend({ rows, days }: { rows: Reading[]; days: number }) {
  if (!rows.length)
    return <Typography>No measurements in this period.</Typography>;
  const values = rows.map((row) => row.value);
  const max = Math.max(...values),
    min = Math.min(...values);
  const now = Date.now();
  const points = rows.map((row) => ({
    x: 359 - (300 * (now - Date.parse(row.observed_at))) / (days * 86400000),
    y: max === min ? 72 : 122 - (100 * (row.value - min)) / (max - min),
    row,
  }));
  return (
    <Stack gap={1}>
      <Typography variant="h2">
        {rows[0].metric === "weight" ? "Weight" : "Pulse"} trend ({rows[0].unit}
        )
      </Typography>
      <svg
        role="img"
        aria-label={
          rows.length +
          " measurements over " +
          days +
          " days. Exact values below."
        }
        viewBox="0 0 380 160"
        style={{ width: "100%", background: "#f5f8f9", borderRadius: 12 }}
      >
        {[22, 72, 122].map((y) => (
          <line key={y} x1="59" x2="359" y1={y} y2={y} stroke="#c9dadc" />
        ))}
        <g fill="#294e62" fontSize="14">
          <text x="8" y={max === min ? 77 : 27}>
            {max}
          </text>
          {max !== min && (
            <text x="8" y="127">
              {min}
            </text>
          )}
          <text x="59" y="148">
            {days} days ago
          </text>
          <text x="359" y="148" textAnchor="end">
            Now
          </text>
        </g>
        {points.map(({ x, y, row }) => (
          <circle key={row.reading_id} cx={x} cy={y} r="5" fill="#006b60">
            <title>
              {row.value} {row.unit} on{" "}
              {new Date(row.observed_at).toLocaleString()}
            </title>
          </circle>
        ))}
      </svg>
      <Typography variant="body2" color="text.secondary">
        Each dot is one reading. Gaps have no recorded value.
      </Typography>
    </Stack>
  );
}
