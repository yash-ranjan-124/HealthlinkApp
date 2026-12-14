import { demoSchedule } from "../visits/demo";
import { demoMonitor } from "../readings/demo";
import type { Item, Progress } from "../care/client";
import { useState } from "react";
import { People, pages } from "./People";
import {
  ClinicError,
  type PeopleClient,
  type Profile,
  type Invitation,
} from "./client";

function synthetic(): PeopleClient {
  let profile: Profile = {
    display_name: "Alex Demo",
    language: "English",
    version: 1,
    conditions: [
      {
        entry_id: "demo",
        label: "Activity",
        effective: "2026-01-01",
        source: "Self-reported",
      },
    ],
  };
  let list: Invitation[] = [];
  let history: Progress[] = [];
  let queue: Item[] = [
    {
      request_id: "demo",
      status: "pending",
      display_name: null,
      created_at: "2026-01-01T12:00:00Z",
    },
  ];
  return {
    assist: {
      choices: async () => [
        {
          plan_id: "demo",
          goal: "Activity journal",
          provider: "demo-provider",
          display_name: "Demo provider",
          expires: null,
        },
      ],
      queue: async () => [],
      share: async () => {},
      manual: async () => {
        throw new Error();
      },
      generate: async () => {
        throw new Error();
      },
      decide: async () => {},
    },
    research: {
      catalog: async () => [],
      visits: async () => [],
      totals: async () => [],
      transition: async () => {},
      interest: async () => "demo",
      exportUrl: "#",
    },
    ops: {
      feed: async () => ({ personalized: false, items: [] }),
      personalize: async () => {},
      survey: async () => ({ version: 0, survey_open: true }),
      submit: async () => "demo",
      cases: async () => [],
      decide: async () => {},
      feedback: async () => [],
      metrics: async () => ({
        oldest: null,
        as_of: new Date().toISOString(),
        cohort: null,
        settings: { version: 0, survey_open: true },
        recent: [],
        reports: [],
      }),
      settings: async () => {},
      report: async () => "demo",
      download: () => "#",
      encounters: async () => [],
      save: async () => {},
    },
    plans: {
      today: async () => ({ latest: null, visit: null, unread: 0, tasks: [] }),
      schedule: async () => ({ items: [], muted: false }),
      coach: async () => [],
      reviews: async () => [],
      approve: async () => {},
      report: async () => {},
      mute: async () => {},
      follow: async () => {},
    },
    monitor: demoMonitor(),
    inbox: {
      list: async () => [
        { request_id: "demo", display_name: "Sam Demo", skill: "Coaching" },
      ],
      read: async () => [],
      send: async () => 1,
      watch: () => () => {},
    },
    schedule: demoSchedule(),
    care: {
      matches: async () => [
        {
          coach: "demo",
          display_name: "Jordan Reed",
          skill: "Activity",
          available: true,
        },
      ],
      history: async () => history,
      async submit() {
        if (history.some((h) => h.status === "pending"))
          throw new ClinicError(409);
        history = [
          {
            request_id: crypto.randomUUID(),
            status: "pending",
            skill: "Activity",
            display_name: "Jordan Reed",
            reason: null,
          },
          ...history,
        ];
      },
      queue: async (status) => queue.filter((r) => r.status === status),
      async chart(key) {
        if (!queue.some((r) => r.request_id === key && r.status === "accepted"))
          throw new ClinicError(403);
        return {
          display_name: "Alex Demo",
          language: "English",
          label: "Activity",
          source: "Self-reported",
          effective: "2026-01-01",
        };
      },
      async change(key, action) {
        if (action === "accept")
          queue = queue.map((r) =>
            r.request_id === key
              ? { ...r, status: "accepted", display_name: "Alex Demo" }
              : r,
          );
        else queue = queue.filter((r) => r.request_id !== key);
        history = history.map((r) =>
          r.request_id === key
            ? { ...r, status: action === "end" ? "ended" : "withdrawn" }
            : r,
        );
      },
    },
    profile: async () => profile,
    async save(input, version) {
      if (version !== profile.version) throw new ClinicError(412);
      profile = { ...profile, ...input, version: version + 1 };
      return profile;
    },
    async append(input, key) {
      profile = {
        ...profile,
        conditions: [
          { ...input, entry_id: key, source: "Self-reported" },
          ...profile.conditions,
        ],
      };
      return profile;
    },
    directory: async () => [
      {
        actor: "demo",
        display_name: "Jordan Reed",
        kind: "coach",
        specialty: "Activity",
        available: true,
      },
    ],
    invitations: async () => list,
    async invite(input) {
      if (list.some((i) => i.email === input.email && !i.revoked))
        throw new ClinicError(409);
      list = [
        {
          ...input,
          invite_id: crypto.randomUUID(),
          expires_at: new Date(Date.now() + 7 * 86400000).toISOString(),
          revoked: false,
        },
        ...list,
      ];
    },
    async revoke(key) {
      list = list.map((item) =>
        item.invite_id === key ? { ...item, revoked: true } : item,
      );
    },
  };
}
function Preview({ path }: { path: keyof typeof pages }) {
  const [api] = useState(synthetic);
  return <People api={api} path={path} />;
}
export default { title: "People", component: Preview };
export const History = { args: { path: "/health/history" } };
export const Directory = { args: { path: "/care-team" } };
export const Invitations = { args: { path: "/admin/people" } };

export const CoachQueue = { args: { path: "/coach/queue" } };
export const Readings = { args: { path: "/health/readings" } };
export const Reviews = { args: { path: "/coach/alerts" } };
export const Visits = { args: { path: "/visits" } };
export const Inbox = { args: { path: "/inbox" } };
export const Today = { args: { path: "/today" } };
export const Surveys = { args: { path: "/surveys" } };
export const Trials = { args: { path: "/trials" } };
export const ShareReview = { args: { path: "/health/share" } };
