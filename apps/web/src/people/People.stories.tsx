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
    conditions: [],
  };
  let list: Invitation[] = [];
  return {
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
