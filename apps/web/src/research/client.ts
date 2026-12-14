import type { components } from "../../../../packages/contracts/api";
type Schema = components["schemas"];
export type Study = Schema["StudyView"];
export type Change = Schema["Transition"];
export interface Research {
  catalog(): Promise<Study[]>;
  visits(): Promise<Study[]>;
  interest(site: string): Promise<string>;
  transition(key: string, body: Change): Promise<void>;
  totals(): Promise<Schema["StudyTotal"][]>;
  exportUrl: string;
}
type Request = <T>(path: string, method?: string, data?: unknown) => Promise<T>;
export function research(request: Request, base: string): Research {
  return {
    catalog: () => request("/studies"),
    visits: () => request("/study-visits"),
    interest: (site) => request("/studies/" + site + "/interest", "POST"),
    transition: (key, body) =>
      request("/enrollments/" + key + "/transitions", "POST", body),
    totals: () => request("/research/totals"),
    exportUrl: base + "/research/export",
  };
}
