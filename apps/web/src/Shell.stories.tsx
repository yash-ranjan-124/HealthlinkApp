import { Shell } from "./Shell";
export default { component: Shell, args: { status: "ready", retry: () => {} } };
export const Empty = {};
export const Loading = { args: { status: "loading" } };
export const ErrorState = { args: { status: "error" } };
export const Denied = { args: { status: "denied" } };
export const Staff = { args: { initialRole: "Coach" } };
export const Narrow = {
  decorators: [
    (Story: () => React.ReactNode) => (
      <div style={{ width: 320 }}>
        <Story />
      </div>
    ),
  ],
};
