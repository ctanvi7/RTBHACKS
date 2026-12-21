import type { Intelligence } from "./intelligence.ts";
export const staff = [
  "Olivia",
  "Ivy",
  "Max",
  "Mia",
  "Finn",
  "Nova",
  "Leo",
  "Ada",
  "Sam",
  "Kai",
  "Zoe",
  "Ari",
  "Noor",
];
export const roles = [
  "CEO",
  "Researcher",
  "Engineer",
  "Designer",
  "Financial analyst",
  "QA lead",
  "Marketing",
  "Writer",
  "Data analyst",
  "Travel planner",
  "Event planner",
  "Product manager",
  "Strategist",
];
export const colors = [
  "#efb956",
  "#55a974",
  "#569deb",
  "#ef8498",
  "#7463b3",
  "#16b6ab",
  "#b47642",
  "#328396",
  "#ab5569",
  "#bb5841",
  "#ca9940",
  "#55864a",
  "#7693ab",
];
export const example =
  "Organise a Christmas charity fundraiser for 200 college students with a maximum budget of ₹25,000. Research appropriate fundraising activities, create an event schedule, prepare a complete financial budget, design the event branding, build a responsive registration landing page and produce a final event report. Verify that all deliverables are consistent and the budget stays within the approved limit.";
export const steps = [
  "Scope and schedule",
  "Activity shortlist",
  "Registration page",
  "Brand identity",
  "Cost allocation",
  "Quality review",
];
export const deps = [[], [0], [1, 3, 4], [1], [1], [0, 1, 2, 3, 4]];
export type Brief = {
  title: string;
  goal: string;
  people: number;
  budget: number;
  notes: string;
  palette?: string;
};
export type EventRow = {
  id: number;
  role?: number;
  action?: string;
  invalidated?: number[];
  info: string;
  time: string;
  actor?: string;
  seq?: number;
  kind?: string;
  sha?: string;
  sender?: string;
  recipient?: string;
  message_id?: string;
  detail?: {
    status?: string;
    sandbox_id?: string;
    exit_code?: number;
    cleanup_status?: string;
    reason?: string;
    checks?: {
      name?: string;
      check?: string;
      passed?: boolean | null;
      status?: string;
    }[];
  };
};
export type Mission = Brief & {
  key: string;
  decision?: Choice | null;
  stale?: number[];
  knowledge?: Fact[];
  versions?: {
    budget: number;
    people: number;
    files: Record<string, string>;
    at: string;
    count?: number;
  }[];
  reviews?: {
    at: string;
    attempt: number;
    sha: string;
    review?: string;
    checks: { check: string; passed: boolean; role: number }[];
    issues: { target: number; correction: string }[];
  }[];
  log: EventRow[];
  state: string;
  live: boolean;
  category?: "event" | "website" | "launch";
  mode?: "tools" | "openai";
  plan?: {
    summary: string;
    tasks: { role: number; needs: number[]; objective: string }[];
  };
  plan_hash?: string;
  intelligence?: Intelligence | null;
  preflight_team?: number[];
  review_brand?: boolean;
  research_topic?: string;
  done?: number[];
  active?: number[];
  review?: string;
  results?: Record<number, string>;
  files?: string[];
  offline?: boolean;
};
export const blank = {
  title: "Christmas for a Cause",
  goal: example,
  people: 200,
  budget: 25000,
  notes: "",
};
export function ready(done: number[], graph = deps) {
  return graph.flatMap((d, i) =>
    !done.includes(i) && d.every((j) => done.includes(j)) ? [i] : [],
  );
}
export function costs(m: Brief) {
  const labels = [
    "Venue & utilities",
    "Refreshments",
    "Activity materials",
    "Sound & equipment",
    "Promotion",
    "Contingency",
  ];
  let left = m.budget;
  return [20, 32, 16, 12, 8, 12].map((n, i) => {
    const total = i === 5 ? left : Math.floor((m.budget * n) / 100);
    left -= total;
    return { label: labels[i], total };
  });
}
export function fixture(m: Brief, id: number, log: EventRow[]) {
  const get = (i: number) => replay(log).rows.find((e) => e.id === i)?.info;
  const event = /fundrais|charity/i.test(m.goal);
  switch (id) {
    case 0:
      return (
        "14:00 · Volunteer briefing and setup\n15:00 · Welcome and check-in for " +
        m.people +
        " guests\n15:30 · Activity stations\n17:00 · Community showcase\n17:45 · Closing remarks\n18:00 · Cleanup and reconciliation"
      );
    case 1:
      return event
        ? "Run a student craft market with donated materials and a pay-what-you-wish music showcase. Split arrivals across four stations of " +
            Math.ceil(m.people / 4) +
            " seats. A voluntary ₹150 contribution per guest would yield ₹" +
            150 * m.people +
            " at full participation. Confirm the beneficiary and collection process with campus staff."
        : "Set up a welcome desk, facilitated small-group workshop and open showcase. Assign a volunteer to each station and collect feedback at closing.";
    case 3:
      return (
        m.title +
        " · " +
        (event ? "Give a little. Gather together." : "A day to connect.") +
        (m.palette === "midnight"
          ? "\nNavy #183958 · Mint #a3e6d0"
          : "\nForest #173e36 · Champagne #edc27e · Ivory #fff8e9")
      );
    case 4:
      return (
        costs(m)
          .map((c) => c.label + " ₹" + c.total)
          .join(" · ") +
        "\nRefreshments allowance per guest ₹" +
        (costs(m)[1].total / m.people).toFixed(2)
      );
    case 2:
      return get(3)?.split("\n")[0] + "\n" + get(1);
    case 5: {
      const rows = costs(m);
      if (
        ![0, 1, 2, 3, 4].every((i) => get(i)?.trim()) ||
        rows.some((c) => c.total <= 0) ||
        rows.reduce((n, c) => n + c.total, 0) > m.budget ||
        rows[1].total < m.people
      )
        throw Error(
          "Check failed. Allow at least ₹1 per guest for refreshments and fund each category. Revise the budget.",
        );
      return (
        "Passed · All five inputs present. Six positive allocations within ₹" +
        m.budget +
        ". Refreshments cover at least ₹1 per guest. Prices are illustrative, pending supplier quotes."
      );
    }
    default:
      throw Error("Unknown task");
  }
}
export function entry(id: number, info: string) {
  return { id, info, time: new Date().toISOString() };
}

export type Fact = {
  category: string;
  text: string;
  topic: string;
  at: string;
  project?: string;
  id?: number;
};
export type Choice = {
  question: string;
  options: Record<string, string>;
  affected: number[];
};
export const designChoice: Choice = {
  question:
    "Which identity should Mia use for the campaign and registration page?",
  options: {
    evergreen: "Evergreen · forest green and gold",
    midnight: "Midnight · navy and mint",
  },
  affected: [3, 2, 5],
};
export function replay(log: EventRow[], count = log.length) {
  const outputs = new Map<number, EventRow>(),
    working = new Set<number>();
  for (const row of log.slice(0, count)) {
    if (row.action === "ack" && row.role != null) working.add(row.role % 6);
    if (row.action === "planned") working.delete(0);
    if (
      row.kind === "control" ||
      row.kind === "error" ||
      row.kind === "waiting"
    )
      working.clear();
    if (row.id >= 0) {
      outputs.set(row.id, row);
      working.delete(row.id);
    }
    if (row.kind === "revision") working.delete(5);
    for (const role of row.invalidated ?? []) outputs.delete(role);
  }
  return {
    active: [...working],
    rows: [...outputs.values()],
    done: [...outputs.keys()],
  };
}
export function demoReady(m: Mission) {
  return ready(replay(m.log).done).filter((i) => !(m.decision && i === 3));
}
export function demoImpact(m: Mission, people: number, budget: number) {
  if (people !== m.people) return [0, 1, 2, 4, 5];
  return budget !== m.budget ? [4, 5] : [];
}
export function hiring(team: number[], m?: Mission) {
  const graph = m?.plan?.tasks.map((t) => t.needs) ?? deps;
  const needs = [
    /schedule|programme|agenda/i,
    /research|activities/i,
    /website|registration|landing page/i,
    /brand|design|logo/i,
    /budget|cost|financial/i,
    /verify|review|quality/i,
  ];
  return graph.flatMap((_, role) => {
    if (team.includes(role)) return [];
    const blocked = new Set([role]);
    for (let pass = 0; pass < graph.length; pass++)
      graph.forEach((inputs, i) => {
        if (inputs.some((k) => blocked.has(k))) blocked.add(i);
      });
    blocked.delete(role);
    const requested = m?.goal.match(needs[role])?.[0];
    return [
      {
        role,
        requested,
        reason: m?.plan?.tasks[role].objective ?? steps[role],
        blocks: [...blocked],
      },
    ];
  });
}
