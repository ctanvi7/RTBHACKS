/** Browser-local deterministic preflight. Never represented as server evidence. */
export type Severity = "blocking" | "warning" | "info";
export type Readiness = "ready" | "review" | "blocked";
export type Finding = {
  code: string; category: string; severity: Severity; title: string;
  explanation: string; evidence: string[]; correction: string;
  affected_agents: number[]; affected_tasks: number[];
};
export type Intelligence = {
  status: Readiness; summary: string; findings: Finding[];
  checked_at: string; input_digest: string; report_digest: string;
};
export const required = [[1], [], [0,1,3,4], [], [1], [0,1,2,3,4]];
const roles = ["Olivia", "Ivy", "Max", "Mia", "Finn", "Nova"];
const roleIds = [0,1,2,3,4,5];
const integer = (n: unknown): n is number => typeof n === "number" && Number.isInteger(n);
const positive = (n: unknown): n is number => integer(n) && n > 0 && n <= 10000000;
const text = (s: unknown): s is string => typeof s === "string" && !!s.trim();
const ids = (xs: unknown[]) => [...new Set(xs.filter(integer))].sort((a,b) => a-b);
type Dict = Record<string, unknown>;
function canonical(value: unknown): string {
  if (typeof value === "number" && !Number.isFinite(value))
    return canonical({$nonfinite: Number.isNaN(value) ? "NaN" : value > 0 ? "Infinity" : "-Infinity"});
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value && typeof value === "object") return "{" + Object.keys(value).sort().filter(k => (value as Dict)[k] !== undefined)
    .map(k => JSON.stringify(k) + ":" + canonical((value as Dict)[k])).join(",") + "}";
  return JSON.stringify(value ?? null);
}
async function digest(value: unknown) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(canonical(value)));
  return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2,"0")).join("");
}
// Shelled Omni whole-clause parser, adapted to require explicit INR currency.
const MAX_BUDGET = 10_000_000;
const AMOUNT = String.raw`(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})`;
const BOUND_RE = new RegExp(
  String.raw`^\s*(?:(?:minimum\s+budget(?:\s+of)?|budget(?:\s+of)?\s+(?:at\s+least|no\s+less\s+than)|budget\s+minimum)\s*:?\s*(?:INR|₹)\s*(?<lowerAmount>${AMOUNT})|(?:maximum\s+budget(?:\s+of)?|budget(?:\s+of)?\s+(?:at\s+most|no\s+more\s+than)|budget\s+maximum)\s*:?\s*(?:INR|₹)\s*(?<upperAmount>${AMOUNT}))\s*\.?\s*$`,
  "i",
);
function parseAmount(value: string): number | null {
  const amount = Number(value.replace(/,/g, ""));
  return Number.isSafeInteger(amount) && amount <= MAX_BUDGET ? amount : null;
}
export function explicitBudgetBounds(goal: string): [number[], number[]] {
  const lowers: number[] = [], uppers: number[] = [];
  for (const clause of goal.split(/\n|;|(?<=\.)\s+/)) {
    const match = BOUND_RE.exec(clause);
    if (!match?.groups) continue;
    const {lowerAmount, upperAmount} = match.groups;
    if (lowerAmount !== undefined) {
      const amount = parseAmount(lowerAmount);
      if (amount !== null) lowers.push(amount);
    } else if (upperAmount !== undefined) {
      const amount = parseAmount(upperAmount);
      if (amount !== null) uppers.push(amount);
    }
  }
  return [lowers, uppers];
}
export async function analyze(brief: Dict, plan: Dict, requiredEdges = required): Promise<Intelligence> {
  const findings: Finding[] = [];
  function add(code: string, category: string, severity: Severity, title: string,
    explanation: string, evidence: string[], correction: string, agents: number[] = [], tasks: number[] = []) {
    findings.push({code, category, severity, title, explanation, evidence, correction, affected_agents: ids(agents), affected_tasks: ids(tasks)});
  }
  for (const field of ["title","goal"]) if (!text(brief[field]))
    add("MISSING_" + field.toUpperCase(), "mission", "blocking", "Missing mission " + field,
      "The mission cannot be planned without this field.", [field + " is empty or missing."],
      "Enter a mission " + field + ".", [0]);
  const {people, budget} = brief;
  const event = (brief.category ?? "event") === "event";
  if (!positive(people)) add("INVALID_PEOPLE", "mission", "blocking", "Invalid attendance",
    "Attendance must be a positive integer within the supported range.",
    ["people must be an integer from 1 to 10000000."], "Enter a valid attendance count.", [0,4]);
  if (!positive(budget)) add("INVALID_BUDGET", "budget", "blocking", "Invalid budget",
    "Budget must be a positive integer in INR within the supported range.",
    ["budget must be an integer from 1 to 10000000."], "Enter a valid positive INR budget.", [4], [4]);
  else if ((event && positive(people) && budget < 50 * people) || (!event && budget < 1000))
    add("LOW_BUDGET","budget","warning","Review the budget",
      "This is a review heuristic, not a supplier quote or a claim of financial infeasibility.",
      [`Budget: INR ${budget}.`, ...(event ? [`Attendance: ${people}.`, "Review threshold: INR 50 per person."] : ["Review threshold: INR 1000 total."])],
      "Confirm cost estimates, reduce scope, or acknowledge this uncertainty.", [4],[4]);
  const goal = typeof brief.goal === "string" ? brief.goal : "";
  const [lower, upper] = explicitBudgetBounds(goal);
  const caps = [...upper, ...(positive(budget) ? [budget] : [])];
  if (lower.length && caps.length && Math.max(...lower) > Math.min(...caps))
    add("CONTRADICTORY_BUDGET_BOUNDS","contradiction","blocking","Contradictory budget limits",
      "The explicitly stated minimum exceeds an explicit or structured budget cap.",
      [`Required minimum: INR ${Math.max(...lower)}.`, `Applicable maximum: INR ${Math.min(...caps)}.`],
      "Make the minimum and maximum consistent, then replan.", [0,4],[4]);
  const team = brief.team, roster = Array.isArray(team) ? ids(team) : [];
  const missing = roleIds.filter(i => !roster.includes(i));
  if (missing.length) add("MISSING_REQUIRED_AGENTS","readiness","blocking","Required specialists missing",
    "The existing scheduler requires all six core roles before execution.",
    ["Missing: " + missing.map(i => roles[i]).join(", ") + "."],
    "Hire the missing specialists and review a fresh plan.",missing,missing);
  if (!Array.isArray(team) || team.some(i => !integer(i) || i < 0 || i >= 13) || roster.length !== team.length)
    add("INVALID_ROSTER","readiness","blocking","Invalid team roster","The roster contains duplicate or unknown employee IDs.",
      ["Employee IDs must be unique integers from 0 through 12."],"Correct the roster and review a fresh plan.",roster);
  if (!text(plan.summary)) add("MISSING_PLAN_SUMMARY","mission","blocking","Missing plan summary",
    "A founder must be able to review the proposed work.",["plan.summary is empty or missing."],"Generate a new plan.",[0]);
  const byRole = new Map<number,Dict>(); const duplicates: number[] = []; let invalid = false;
  if (Array.isArray(plan.tasks)) {
    for (const raw of plan.tasks) {
      if (!raw || typeof raw !== "object" || !integer(raw.role) || !roleIds.includes(raw.role)) { invalid=true; continue; }
      if (byRole.has(raw.role)) duplicates.push(raw.role);
      else byRole.set(raw.role, raw);
    }
  } else invalid=true;
  const absent = roleIds.filter(i => !byRole.has(i));
  if (invalid || duplicates.length || absent.length) add("INVALID_TASK_ROLES","dependencies","blocking","Invalid task assignments",
    "The plan must contain exactly one task for each core role.",
    ["Missing roles: " + absent.join(","),"Duplicate roles: " + ids(duplicates).join(","),"Malformed or unknown roles: " + (invalid ? "yes" : "no")],
    "Generate one valid assignment for each required role.", [...absent,...duplicates],[...absent,...duplicates]);
  const graph = new Map<number,Set<number>>();
  for (const role of ids([...byRole.keys()])) {
    const task = byRole.get(role)!, needs = task.needs;
    if (!text(task.objective)) add("MISSING_TASK_OBJECTIVE","mission","blocking","Missing task objective",
      "The assigned specialist has no defined objective.",[`Task ${role} has an empty objective.`],"Specify the task objective.",[role],[role]);
    if (!Array.isArray(needs) || needs.some(i => !integer(i) || !byRole.has(i))) {
      add("UNKNOWN_DEPENDENCY","dependencies","blocking","Unknown task dependency",
        "A dependency is missing from the task list or has an invalid ID.",[`Task ${role} must reference existing numeric task IDs.`],
        "Replace invalid references with existing task IDs.",[role],[role]); continue;
    }
    const edges = new Set<number>(needs); graph.set(role, edges);
    if (edges.size !== needs.length || edges.has(role)) add("INVALID_DEPENDENCY_EDGE","dependencies","blocking","Duplicate or self dependency",
      "A task cannot depend on itself or contain duplicate edges.",[`Task ${role} dependency IDs: ` + needs.join(",")],
      "Remove duplicated or self-referencing edges.",[role],[role]);
    const gaps = requiredEdges[role].filter(i => !edges.has(i));
    if (gaps.length) add("MISSING_REQUIRED_DEPENDENCY","dependencies","blocking","Missing required handoff",
      "The existing execution tool requires these task outputs.",[`Task ${role} is missing dependencies ` + gaps.join(",")],
      "Include the required task outputs before this task.",[role,...gaps],[role,...gaps]);
  }
  if (graph.size === byRole.size && graph.size) {
    const done = new Set<number>();
    for (;;) {
      const batch = [...graph].filter(([i, needs]) => !done.has(i) && [...needs].every(n => done.has(n))).map(([i]) => i);
      if (!batch.length) break; batch.forEach(i => done.add(i));
    }
    const pending = ids([...graph.keys()].filter(i => !done.has(i)));
    if (pending.length) add("CYCLIC_DEPENDENCIES","dependencies","blocking","Dependency graph cannot complete",
      "The remaining task dependency graph contains a cycle.",["Unreachable task IDs: " + pending.join(",")],
      "Remove cyclic dependencies and regenerate the plan.",pending,pending);
  }
  if (event && positive(people) && people >= 1000) add("LARGE_EVENT_COORDINATION","operations","warning","Large event coordination",
    "The specified attendance is at least 1,000; capacity and staffing need confirmation.",[`Attendance: ${people}.`],
    "Confirm venue capacity, staffing, and contingency arrangements.",[0],[0]);
  if (brief.review_brand === true) add("FOUNDER_CHECKPOINT","operations","info","Founder decision checkpoint",
    "The mission requests a brand checkpoint, so some work may wait for the founder.",["review_brand is true."],
    "Respond to the existing Founder Inbox decision when requested.",[3],[3]);
  if (positive(budget)) add("BUDGET_EVIDENCE_LIMIT","budget","info","Cost evidence not verified",
    "The preflight checks supplied budget and constraints; it does not verify supplier pricing.",[`Budget: INR ${budget}.`],
    "Validate real-world prices before spending.",[4],[4]);
  const count = (s: Severity) => findings.filter(f => f.severity === s).length;
  const status: Readiness = count("blocking") ? "blocked" : count("warning") ? "review" : "ready";
  const summary = `${count("blocking")} blocking, ${count("warning")} warning, ${count("info")} informational.`;
  const input_digest = await digest({brief,plan});
  const body = {input_digest, status, summary, findings};
  return {...body, checked_at: new Date().toISOString(), report_digest: await digest(body)};
}
