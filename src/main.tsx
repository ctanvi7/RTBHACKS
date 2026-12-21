import { createRoot } from "react-dom/client";
import { useState, useEffect, lazy, Suspense } from "react";
import { HashRouter, useNavigate, useLocation } from "react-router-dom";
import { create } from "zustand";
import { persist } from "zustand/middleware";
import { motion } from "motion/react";
import {
  House,
  ArrowRight,
  Play,
  Rotate3D,
  Mouse,
  Users,
  BookOpen,
  Gift,
  Inbox,
  Settings,
  Plus,
  X,
  Focus,
  Pause,
  PanelLeft,
  ChevronDown,
  History,
  Check,
  Download,
  Snowflake,
  ChevronRight,
  ClipboardList,
  ShieldCheck,
} from "lucide-react";
import {
  blank,
  staff,
  roles,
  steps,
  colors,
  demoReady,
  replay,
  designChoice,
  hiring,
  entry,
  deps,
  fixture,
  costs,
  type Mission,
  type Brief,
} from "./mission";
import { checked, serverFile, subscribe, projectUrl } from "./server";
import { analyze } from "./intelligence";
import { Preflight } from "./Preflight";
import { deliver, website } from "./files";
import "@fontsource/dm-sans/latin-500.css";
import "@fontsource/dm-sans/latin-700.css";
import "@fontsource/fraunces/latin-500.css";
import "./style.css";
import { Court, Documents, Knowledge, Player, post } from "./Workspace";
const World = lazy(() => import("./world"));
const roomPages = [
  "Company Brain",
  "Plan",
  "Quality Court",
  "Founder Inbox",
  "Employees",
  "Deliverables",
];
const menu = [
  "Office",
  "Employees",
  "Projects",
  "Company Brain",
  "Deliverables",
  "Founder Inbox",
  "Settings",
];
const icons = [House, Users, ClipboardList, BookOpen, Gift, Inbox, Settings];
type Data = {
  company: string;
  team: number[];
  notes: string;
  jobs: Mission[];
  names: string[];
  palette: string[];
  festive: boolean;
  quality: number;
  guest: boolean;
};
const initial: Data = {
  company: "",
  team: [0, 1, 2, 3, 4, 5],
  jobs: [],
  notes: "",
  names: staff,
  palette: colors,
  festive: true,
  quality: 1,
  guest: false,
};
const useData = create<Data>()(
  persist(() => initial, {
    name:
      "tinycorp-v1" +
      (document.querySelector<HTMLMetaElement>('meta[name="tinycorp-company"]')
        ?.content ?? ""),
  }),
);
const update = useData.setState;
function change(key: string, fn: (m: Mission) => Mission) {
  update((d) => ({ jobs: d.jobs.map((j) => (j.key === key ? fn(j) : j)) }));
}
const current = (key: string) =>
  useData.getState().jobs.find((j) => j.key === key)!;
const activeRuns = new Set<string>();
const streams = new Map<string, AbortController>();
function receive(key: string, next: Partial<Mission>) {
  change(key, (j) =>
    next.log && next.log.length < j.log.length
      ? j
      : { ...j, ...next, offline: false },
  );
}
async function run(key: string) {
  if (current(key).live) {
    streams.get(key)?.abort();
    const controller = new AbortController();
    streams.set(key, controller);
    try {
      await subscribe(
        key,
        (next) => {
          if (!controller.signal.aborted) receive(key, next);
        },
        controller.signal,
      );
    } catch {
      if (!controller.signal.aborted)
        change(key, (j) => ({ ...j, offline: true, active: [] }));
    } finally {
      if (streams.get(key) === controller) streams.delete(key);
    }
    return;
  }
  if (activeRuns.has(key)) return;
  activeRuns.add(key);
  try {
    while (current(key).state === "Running") {
      const m = current(key);
      if (!m) return;
      const ids = demoReady(m);
      if (!ids.length && m.decision) {
        change(key, (j) => ({ ...j, state: "Waiting" }));
        break;
      }
      if (!ids.length) {
        change(key, (j) => ({
          ...j,
          state: "Delivered",
          stale: [],
          versions: [
            ...(j.versions || []),
            {
              at: new Date().toISOString(),
              budget: j.budget,
              people: j.people,
              count: j.log.length,
              files: {},
            },
          ],
          log: [...j.log, entry(-1, "Released to the delivery room")],
        }));
        break;
      }
      const batch = await Promise.all(
        ids.map(async (i) => {
          await new Promise((r) => setTimeout(r, 1800));
          return entry(i, fixture(m, i, m.log));
        }),
      );
      if (current(key).state === "Running")
        change(key, (j) => ({
          ...j,
          stale: j.stale?.filter((i) => !ids.includes(i)),
          log: [...j.log, ...batch],
        }));
    }
  } catch (e) {
    change(key, (j) => ({
      ...j,
      state: "Blocked",
      log: [...j.log, entry(-1, String(e))],
    }));
  } finally {
    activeRuns.delete(key);
  }
}
function Preview({ mission: m }: { mission: Mission }) {
  const [page, set] = useState(""),
    [failure, failed] = useState(false);
  useEffect(() => {
    let mounted = true;
    if (m.live)
      serverFile(m.key, "index.html")
        .then((b) => b.text())
        .then((html) => {
          if (mounted) set(html);
        })
        .catch(() => {
          if (mounted) failed(true);
        });
    return () => {
      mounted = false;
    };
  }, [m.key, m.live]);
  return failure ? (
    <p role="alert">Unable to verify the registration preview.</p>
  ) : m.live && !page ? (
    <p>Verifying page…</p>
  ) : (
    <iframe
      title="Registration preview"
      sandbox="allow-scripts"
      referrerPolicy="no-referrer"
      srcDoc={m.live ? page : website(m)}
    />
  );
}
function App() {
  const d = useData(),
    nav = useNavigate(),
    landing = useLocation().pathname != "/office" || !d.company;
  const [compact, fold] = useState(false),
    [quiet, mute] = useState(false);
  const [saving, busy] = useState(false);
  const [page, show] = useState(""),
    [focus, setFocus] = useState(-1),
    [panels, toggle] = useState(true),
    [pause, freeze] = useState(false),
    [draft, edit] = useState<Brief>(blank),
    [api, available] = useState(false),
    [execution, mode] = useState("demo"),
    [category, setCategory] = useState("event"),
    [topic, setTopic] = useState(""),
    [askBrand, reviewBrand] = useState(false),
    [server, setServer] = useState(false),
    [memory, setMemory] = useState({ version: 0, notes: "" }),
    [error, warn] = useState(""),
    [acknowledgement, acknowledge] = useState(""),
    [cursor, seek] = useState(0),
    [reset, restart] = useState(0);
  const live = execution !== "demo";
  const m = d.jobs[0] as Mission | undefined,
    gaps = hiring(d.team, m),
    missing = gaps.map((g) => g.role),
    report = m?.intelligence,
    rosterChanged = !!(report && m?.preflight_team &&
      (m.preflight_team.length !== d.team.length || m.preflight_team.some(id => !d.team.includes(id)))),
    acknowledgementKey = m && report ? m.key + ":" + report.report_digest : "",
    acknowledged = !!acknowledgementKey && acknowledgement === acknowledgementKey,
    preflightDenied = !!report && (report.status === "blocked" || rosterChanged ||
      (report.status === "review" && !acknowledged)),
    inbox = d.jobs.filter(
      (j) =>
        j.state === "Approval" ||
        j.state === "Blocked" ||
        (j.decision && j.state !== "Cancelled" && j.state !== "Approval"),
    ),
    done = m?.live ? (m.done ?? []) : replay(m?.log || []).done,
    active =
      page === "Replay" && m
        ? replay(m.log, cursor + 1).active
        : m?.state === "Running"
          ? m.live
            ? (m.active ?? [])
            : demoReady(m)
          : [],
    xp =
      d.jobs.filter((j) => j.state === "Delivered" || !!j.versions?.length)
        .length * 100;
  const locked = d.jobs.some((j) => ["Running", "Paused"].includes(j.state));
  useEffect(() => {
    fetch("/api/v1/status")
      .then(checked)
      .then((r) => r.json())
      .then(async (info) => {
        available(info.enabled);
        if (!info.tools) return;
        setServer(true);
        const brain = await (
          await checked(await fetch("/api/v1/brain"))
        ).json();
        setMemory(brain);
        if (!useData.getState().notes && brain.notes)
          update({ notes: brain.notes });
      })
      .catch(() => {});
    d.jobs
      .filter((j) => j.live || j.state === "Running")
      .forEach((j) => run(j.key));
  }, []);
  async function saveBrain() {
    const response = await checked(
      await fetch("/api/v1/brain", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ notes: d.notes, version: memory.version }),
      }),
    );
    setMemory(await response.json());
  }
  function open(s: string) {
    warn("");
    show(s === "Office" ? "" : s);
    if (s === "Office") {
      setFocus(-1);
      restart((n) => n + 1);
    }
    if (s === "Replay") seek(0);
  }
  function select(i: number) {
    if (landing) return;
    setFocus(i);
    open(i < 6 ? roomPages[i] : "Profile");
  }
  function start(guest: boolean, name: string, notes: string) {
    update({
      company: name,
      guest,
      notes,
    });
    nav("/office");
    const objective = notes.split(" · ").slice(1).join(" · ").trim();
    edit(guest ? {...blank} : {...blank, title: (name + " — First mission").slice(0, 75), goal: objective});
    setCategory("event");
    setTopic("");
    open("New mission");
  }
  async function plan() {
    if (saving) return;
    busy(true);
    try {
      await submitPlan();
    } catch (e) {
      warn(String(e));
    } finally {
      busy(false);
    }
  }
  async function submitPlan() {
    const words = draft.goal.match(/\p{L}+/gu) ?? [];
    if (!draft.title.trim() || draft.goal.trim().length < 12 || words.length < 3 || new Set(words.map(w => w.toLowerCase())).size < 3)
      return warn("Enter a meaningful project brief with at least three distinct words describing the work.");
    if (!Number.isInteger(draft.people) || !Number.isInteger(draft.budget) || draft.people < 1 || draft.budget < 1 || draft.people > 10000000 || draft.budget > 10000000)
      return warn("Enter a valid positive whole-number audience and budget.");
    if ((!live || category === "event") && (costs(draft).some(c => c.total <= 0) || Math.floor(draft.budget * 32 / 100) < draft.people))
      return warn("Budget is too small for the event allocation and guest count. Increase the budget or reduce guests.");
    let job: Mission = {
      ...draft,
      notes: d.notes,
      key: crypto.randomUUID(),
      state: "Approval",
      log: live
        ? []
        : [entry(-1, "Demo workflow prepared for founder approval")],
      live,
      category: live ? category as Mission["category"] : "event",
      mode: live ? execution as Mission["mode"] : undefined,
      preflight_team: [...d.team],
      review_brand: askBrand && (!live || category === "event"),
      research_topic: topic,
      decision: askBrand && !live ? designChoice : null,
    };
    if (live) {
      try {
        if (!server) throw Error("Server unavailable");
        if (memory.version && memory.notes.trim() !== d.notes.trim())
          throw Error(
            "Company notes differ. Review and save Company Brain first.",
          );
        if (!memory.version && d.notes.trim()) await saveBrain();
        const res = await fetch("/api/v1/projects", {
          method: "POST",
          signal: AbortSignal.timeout(50000),
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ...draft,
            notes: d.notes,
            team: d.team,
            mode: execution,
            review_brand: category === "event" && askBrand,
            category,
            research_topic: topic,
          }),
        });
        await checked(res);
        job = { ...job, ...(await res.json()) };
      } catch (e) {
        return warn(e instanceof DOMException && e.name === "TimeoutError" ? "Planning timed out. Try again or select Local tools; no AI result was fabricated." : String(e));
      }
    }
    if (!live) {
      const demoPlan = {
        summary: "Local simulated mission workflow",
        tasks: deps.map((needs, role) => ({role, needs, objective: steps[role]})),
      };
      job.plan = demoPlan;
      job.intelligence = await analyze({
        ...draft, notes: d.notes, team: [...d.team], category: "event",
        mode: "demo", review_brand: askBrand, research_topic: "",
      }, demoPlan, deps);
    }
    acknowledge("");
    update((s) => ({ jobs: [job, ...s.jobs] }));
    open("Plan");
  }
  function revisePreflight() {
    if (!m) return;
    edit({title: m.title, goal: m.goal, people: m.people, budget: m.budget, notes: m.notes});
    mode(m.live ? (m.mode || "tools") : "demo");
    setCategory(m.category || "event");
    setTopic(m.research_topic || "");
    reviewBrand(!!m.review_brand);
    acknowledge("");
    open("New mission");
  }
  async function control(state: string) {
    if (!m) return;
    if (state === "Running" && m.state === "Approval" && preflightDenied)
      return warn("Review the current Mission Preflight findings before approving.");
    if (m.live) {
      try {
        let r = await fetch("/api/v1/projects/" + m.key, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ state, plan_hash: m.plan_hash, team: d.team,
            ...(state === "Running" && m.state === "Approval" && acknowledged && report
              ? { intelligence_ack: report.report_digest } : {}) }),
        });
        await checked(r);
        streams.get(m.key)?.abort();
        receive(m.key, await r.json());
        if (state === "Running") {
          open("Office");
          run(m.key);
        } else open("Plan");
      } catch (e) {
        warn(String(e));
        run(m.key);
      }
      return;
    }
    change(m.key, (j) => ({
      ...j,
      state,
      log: [
        ...j.log,
        entry(-1, state === "Running" ? "Founder authorised execution" : state),
      ],
    }));
    if (state === "Running") {
      open("Office");
      run(m.key);
    } else open("Plan");
  }
  function resumeJob(job: Mission) {
    update((s) => ({
      jobs: [job, ...s.jobs.filter((j) => j.key !== job.key)],
    }));
    open(job.state === "Paused" ? "Plan" : "Office");
    if (job.state === "Running") run(job.key);
  }
  async function choose(j: Mission, choice: string) {
    try {
      if (j.live)
        resumeJob({
          ...j,
          ...(await post(projectUrl(j.key) + "/decision", {
            choice,
            plan_hash: j.plan_hash,
          })),
        });
      else {
        const latest = current(j.key);
        resumeJob({
          ...latest,
          state: latest.state === "Paused" ? "Paused" : "Running",
          palette: choice,
          decision: null,
          log: [...latest.log, entry(-1, "Approved identity · " + choice)],
        });
      }
    } catch (err) {
      warn(String(err));
      run(j.key);
    }
  }
  const hire = (i: number) =>
    update({
      team: d.team.includes(i) ? d.team.filter((t) => t !== i) : [...d.team, i],
    });
  const taskNames =
    m?.category === "website"
      ? [
          "Acceptance criteria",
          "Source research",
          "Build website",
          "Interface copy",
          "Resource allocation",
          "Website review",
        ]
      : m?.category === "launch"
        ? [
            "Launch milestones",
            "Market references",
            "Launch page",
            "Campaign copy",
            "Launch allocation",
            "Collateral review",
          ]
        : steps;
  const title = (i: number) =>
    d.names[i] + " · " + (active.includes(i) ? taskNames[i] : roles[i]);
  const brand = (
    <button
      className="brand"
      onClick={() => {
        nav("/");
        open("Office");
      }}
    >
      <span>
        <House size={23} />
      </span>
      ElfWorks
    </button>
  );
  const timeline = (n: number) => (
    <>
      {m?.log
        .slice(0, n)
        .reverse()
        .map((e, i) => (
          <article key={i}>
            <small>
              {new Date(e.time).toLocaleTimeString()} ·{" "}
              {e.actor || d.names[e.id] || "Mission"}{" "}
              {e.seq ? " · #" + e.seq : ""}
            </small>
            <p>{e.info}</p>
            {e.sender && (
              <details>
                <summary>Message identities</summary>
                <p>
                  {e.sender} → {e.recipient}
                </p>
                <p>{e.message_id}</p>
              </details>
            )}
            {e.sha && <p>SHA256 · {e.sha}</p>}
          </article>
        ))}
    </>
  );
  const cards = (ids: number[]) =>
    ids.map((i) => (
      <article key={i}>
        <div className="row">
          <button className="grow" onClick={() => select(i + 6)}>
            <b className="dot" style={{ background: d.palette[i] }} />
            {d.names[i]} · {roles[i]}
          </button>
          {i !== 0 && (
            <button disabled={locked} onClick={() => hire(i)}>
              {d.team.includes(i) ? "Remove" : "+ Hire"}
            </button>
          )}
        </div>
        <small>{taskNames[i] || "Roster only · no event tasks"}</small>
      </article>
    ));
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") open(page ? "" : "Office");
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [page]);
  const idx = focus - 6;
  const gapDetails = gaps.map((g) => (
    <article key={g.role}>
      <b>
        {d.names[g.role]} · {roles[g.role]}
      </b>
      <p>
        {g.requested
          ? "Requested “" + g.requested + "”"
          : "Required for delivery"}{" "}
        · {g.reason}
      </p>
      {!!g.blocks.length && (
        <small>Unblocks {g.blocks.map((i) => taskNames[i]).join(", ")}</small>
      )}
    </article>
  ));
  const newBtn = (
    <button className="primary" onClick={() => open("New mission")}>
      <Plus /> New mission
    </button>
  );
  return (
    <main className={landing ? "home" : "hq"}>
      <div className="stars" />
      {d.festive && d.quality > 0 && !pause && <div className="flurry" />}
      <div className="scene">
        <Suspense fallback={<small>Opening headquarters…</small>}>
          <World
            reset={reset}
            landing={landing}
            focus={focus}
            select={select}
            team={d.team}
            active={active}
            paused={pause}
            quality={d.quality}
            festive={d.festive}
            labels={staff.map((_, i) => title(i))}
            colors={d.palette}
            meeting={m?.state === "Approval"}
          />
        </Suspense>
      </div>
      <header>
        {brand}
        {landing ? (
          <>
            <small className="season">
              <Snowflake size={16} /> WINTER EDITION
            </small>
            <button
              className="outline"
              onClick={() =>
                d.company ? nav("/office") : open("Build your company")
              }
            >
              {d.company ? "Enter office" : "Get started"}{" "}
              <ArrowRight size={17} />
            </button>
          </>
        ) : (
          <>
            <nav>
              {menu.map((s, i) => {
                const Icon = icons[i];
                return (
                  <button
                    title={s}
                    aria-label={s}
                    key={s}
                    onClick={() => open(s)}
                  >
                    <Icon size={18} />
                    <span>{s}</span>
                    {s === "Founder Inbox" && inbox.length
                      ? " · " + inbox.length
                      : ""}
                  </button>
                );
              })}
            </nav>
            <small>
              {d.company} · LV {1 + Math.floor(xp / 300)}
            </small>
          </>
        )}
      </header>
      {landing ? (
        <>
          <section className="hero">
            <small>
              <i /> YOUR AI HEADQUARTERS
            </small>
            <h1>
              One person.
              <br />
              <em>
                An entire <br />
                company.
              </em>
            </h1>
            <p>
              Hire a team, give them a mission, and watch them turn your idea
              into real deliverables.
            </p>
            <div className="row">
              <button
                className="primary"
                onClick={() =>
                  d.company && !d.guest
                    ? nav("/office")
                    : open("Build your company")
                }
              >
                {d.company && !d.guest ? "Enter office" : "Build your company"}{" "}
                <ArrowRight size={19} />
              </button>
              <button
                onClick={() =>
                  d.company
                    ? (edit({...blank}), mode("demo"), setCategory("event"), nav("/office"), open("New mission"))
                    : (mode("demo"), start(true, "Evergreen Studio", ""))
                }
              >
                <Play size={16} /> Explore demo
              </button>
              {import.meta.env.VITE_LIVE_OFFICE_URL && !server && (
                <a href={import.meta.env.VITE_LIVE_OFFICE_URL}>Open live agent workspace <ArrowRight size={16} /></a>
              )}
            </div>
          </section>
          <footer>
            <span>
              <Snowflake size={16} /> Christmas Headquarters
            </span>
            <span>
              <Rotate3D size={17} /> Drag to rotate <Mouse size={16} /> Scroll
              to zoom
            </span>
          </footer>
        </>
      ) : (
        <>
          {panels && focus < 0 && (
            <>
              <aside className="left glass">
                <button
                  className="fold"
                  aria-expanded={!compact}
                  onClick={() => fold(!compact)}
                  aria-label="Toggle mission panel"
                >
                  <ChevronDown size={17} />
                </button>
                <small>
                  {m?.live
                    ? m.mode === "openai"
                      ? "AI · SERVER"
                      : m.mode === "tools"
                        ? "LOCAL TOOLS"
                        : "LEGACY SERVER"
                    : "GUEST DEMO · LOCAL"}
                </small>
                <h3>{m?.title || d.company}</h3>
                {m?.offline && (
                  <button onClick={() => run(m.key)}>
                    Offline · reconnect
                  </button>
                )}
                <div hidden={compact}>
                  <p>
                    {d.team.length} employees · {xp} XP
                  </p>
                  {m && (
                    <>
                      <button onClick={() => open("Plan")}>
                        {m.state} · {done.length}/6 <ChevronRight size={16} />
                      </button>
                      <progress value={done.length} max="6" />
                      {[0, 1, 3, 4, 2, 5].map((i) => (
                        <button key={i} onClick={() => select(i + 6)}>
                          <b
                            className="dot"
                            style={{
                              background: active.includes(i)
                                ? "#fed085"
                                : done.includes(i)
                                  ? "#78deac"
                                  : "#627972",
                            }}
                          />
                          {taskNames[i]}
                        </button>
                      ))}
                    </>
                  )}
                  {m?.decision &&
                  m.state !== "Approval" &&
                  m.state !== "Cancelled" ? (
                    <button
                      className="primary"
                      onClick={() => open("Founder Inbox")}
                    >
                      Choose identity
                    </button>
                  ) : m?.state === "Delivered" ? (
                    <button
                      className="primary"
                      onClick={() => open("Deliverables")}
                    >
                      Open delivery <Gift />
                    </button>
                  ) : (
                    newBtn
                  )}
                </div>
              </aside>
              <aside className="right glass">
                <button
                  className="fold"
                  aria-expanded={!quiet}
                  onClick={() => mute(!quiet)}
                  aria-label="Toggle activity panel"
                >
                  <ChevronDown size={17} />
                </button>
                <small>ACTIVITY LOG</small>
                <div hidden={quiet}>
                  {active.map((i) => (
                    <p key={i}>{title(i)}</p>
                  ))}
                  {m ? (
                    timeline(m.log.length)
                  ) : (
                    <p>Assign an event to begin.</p>
                  )}
                </div>
              </aside>
            </>
          )}
          <div className="dock glass">
            {[
              [Focus, "Overview", () => open("Office")],
              [PanelLeft, "Panels", () => toggle(!panels)],
              [pause ? Play : Pause, "Ambient motion", () => freeze(!pause)],
              [ShieldCheck, "Quality Court", () => open("Quality Court")],
              [History, "Replay", () => open("Replay")],
              [Plus, "New mission", () => open("New mission")],
            ].map(([Icon, s, fn]: any) => (
              <button title={s} aria-label={s} key={s} onClick={fn}>
                <Icon size={19} />
              </button>
            ))}
          </div>
        </>
      )}
      {page && (
        <div
          className={
            "shade " +
            (page === "Profile"
              ? "profile"
              : focus >= 0 && roomPages.includes(page)
                ? "room-drawer"
                : "")
          }
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) open("");
          }}
        >
          <motion.section
            role="dialog"
            aria-label={page}
            initial={{ y: 14, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            className="modal glass"
          >
            <div className="row">
              <h2 className="grow">{page}</h2>
              <button aria-label="Close" onClick={() => open("")}>
                <X />
              </button>
            </div>
            {page === "Build your company" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  start(
                    false,
                    String(f.get("name")).trim(),
                    f.get("purpose") + " · " + f.get("goals"),
                  );
                }}
              >
                {d.guest && (
                  <p>Your guest missions will stay in this workspace.</p>
                )}
                <label>
                  Company name
                  <input
                    name="name"
                    required
                    pattern=".*\S.*"
                    maxLength={50}
                    placeholder="Evergreen Studio"
                  />
                </label>
                <label>
                  Purpose
                  <select name="purpose">
                    {[
                      "Startup",
                      "Student projects",
                      "Creative studio",
                      "Small business",
                      "Personal productivity",
                      "Custom",
                    ].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Objectives and preferences
                  <textarea name="goals" maxLength={900} />
                </label>
                <p>Christmas Headquarters · Choose your team</p>
                {[1, 2, 3, 4, 5].map((i) => (
                  <button type="button" key={i} onClick={() => hire(i)}>
                    {d.team.includes(i) ? "✓" : "+"} {staff[i]}
                  </button>
                ))}
                <button disabled={locked} className="primary">
                  Enter office <ArrowRight />
                </button>
              </form>
            )}
            {page === "New mission" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  plan();
                }}
              >
                <p>{d.guest ? "Example mission — edit the prefilled details to try your own project." : "Your mission brief is editable. Your company objectives remain in Company Brain."}</p>
                <label>
                  Execution mode
                  <select
                    value={execution}
                    onChange={(e) => mode(e.target.value)}
                  >
                    <option value="demo">Demo · simulated tasks</option>
                    {server && (
                      <option value="tools">
                        Local tools · Fetch.ai agents, no LLM
                      </option>
                    )}
                    {api && (
                      <option value="openai">AI provider · Fetch.ai agents</option>
                    )}
                  </select>
                </label>
                <p>
                  {execution === "demo"
                    ? "Visual demo only. Uses timed fixtures and estimated costs."
                    : execution === "tools"
                      ? category !== "event"
                        ? "Research uses Wikipedia. The local team builds downloadable project files."
                        : "Campus fundraiser tools use a curated catalogue and estimated costs. No live web search or language model."
                      : "Planning and approved execution send your brief and company notes to the configured AI provider. Charges may apply."}
                </p>
                {live && (
                  <label>
                    Project category
                    <select
                      value={category}
                      onChange={(e) => {
                        const next = e.target.value;
                        setCategory(next);
                        if (
                          [
                            blank.goal,
                            "Build a responsive website for the campus solar club.",
                            "Launch a campus solar installation service and plan its marketing campaign.",
                          ].includes(draft.goal)
                        ) {
                          const goal =
                            next === "event"
                              ? blank.goal
                              : next === "website"
                                ? "Build a responsive website for the campus solar club."
                                : "Launch a campus solar installation service and plan its marketing campaign.";
                          edit({
                            ...draft,
                            title:
                              next === "event" ? blank.title : "Campus Solar",
                            goal,
                          });
                          setTopic(next === "event" ? "" : "Solar energy");
                        }
                      }}
                    >
                      <option value="event">Event planning</option>
                      <option value="website">Static website</option>
                      <option value="launch">Startup launch</option>
                    </select>
                  </label>
                )}
                {live && category !== "event" && (
                  <label>
                    Research topic
                    <input
                      required
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                      placeholder="Example: Solar energy"
                    />
                  </label>
                )}
                <label>
                  Project name
                  <input
                    required
                    maxLength={75}
                    value={draft.title}
                    onChange={(e) => edit({ ...draft, title: e.target.value })}
                  />
                </label>
                <label>
                  Brief
                  <textarea
                    required
                    maxLength={3000}
                    rows={5}
                    value={draft.goal}
                    onChange={(e) => {
                      let goal = e.target.value;
                      edit({
                        ...draft,
                        goal,
                        people: +(
                          goal
                            .match(
                              /([\d,]+) (?:college students|guests|students|people)/i,
                            )?.[1]
                            .replaceAll(",", "") || draft.people
                        ),
                        budget: +(
                          goal.match(/₹\s*([\d,]+)/)?.[1].replaceAll(",", "") ||
                          draft.budget
                        ),
                      });
                    }}
                  />
                </label>
                <div className="row">
                  {(["people", "budget"] as const).map((k) => (
                    <label key={k}>
                      {k === "people"
                        ? live && category !== "event"
                          ? "Target audience size"
                          : "Guests"
                        : "Max budget (₹)"}
                      <input
                        type="number"
                        min="1"
                        max="10000000"
                        required
                        value={draft[k] || ""}
                        onChange={(e) =>
                          edit({ ...draft, [k]: +e.target.value })
                        }
                      />
                    </label>
                  ))}
                </div>
                {(!live || category === "event") && (
                  <>
                    <p>Guest and budget fields take priority over the brief.</p>
                    <details>
                      <summary>What if I change the budget?</summary>
                      {costs(draft).map((c) => (
                        <p key={c.label}>
                          {c.label} · ₹{c.total}
                        </p>
                      ))}
                      <p>
                        ₹{(draft.budget / Math.max(1, draft.people)).toFixed(2)}{" "}
                        per guest
                      </p>
                    </details>
                    <label className="row">
                      <input
                        style={{ width: "auto" }}
                        type="checkbox"
                        checked={askBrand}
                        onChange={(e) => reviewBrand(e.target.checked)}
                      />
                      Let me choose the campaign colours before design starts
                    </label>
                  </>
                )}
                <button disabled={saving} className="primary">
                  {saving ? "Preparing…" : "Review plan"} <ArrowRight />
                </button>
              </form>
            )}
            {page === "Employees" && (
              <>
                <h3>Smart Hiring</h3>
                <p>
                  {m?.title || "Event planning"} ·{" "}
                  {gaps.length
                    ? gaps.length + " missing capabilities"
                    : "All planned capabilities covered"}
                </p>
                {gapDetails}
                {cards(staff.map((_, i) => i))}
              </>
            )}
            {page === "Profile" && idx >= 0 && (
              <>
                <p>{title(idx)}</p>
                {cards([idx])}
                {(idx === 2 || idx === 5) && m?.live && (
                  <section className="workbench">
                    <h3>Workstation</h3>
                    {m.log.filter(
                      (e) => e.kind === "workstation" && e.role === idx,
                    ).length === 0 && (
                      <p>No sandbox execution record for this mission.</p>
                    )}
                    {m.log
                      .filter((e) => e.kind === "workstation" && e.role === idx)
                      .map((e) => (
                        <article key={e.seq}>
                          <b>
                            Luxor · {String(e.detail?.status || "unknown").toUpperCase()}
                          </b>
                          {e.detail?.sandbox_id && (
                            <p>Session ID · {e.detail.sandbox_id}</p>
                          )}
                          {e.detail?.exit_code !== undefined && (
                            <p>Exit code · {e.detail.exit_code}</p>
                          )}
                          {e.detail?.cleanup_status && (
                            <p>Cleanup · {e.detail.cleanup_status}</p>
                          )}
                          {e.detail?.reason && <p>Reason · {e.detail.reason}</p>}
                          {Array.isArray(e.detail?.checks) &&
                            e.detail.checks.map((check: any, index: number) => (
                              <p key={index}>
                                {check.name || check.check} ·{" "}
                                {check.passed === true
                                  ? "passed"
                                  : check.passed === false
                                    ? "failed"
                                    : check.status || "not verified"}
                              </p>
                            ))}
                        </article>
                      ))}
                    {m.state === "Delivered" && (
                      <>
                        <button
                          onClick={() =>
                            deliver(
                              m,
                              idx === 2 ? "index.html" : "qa.json",
                            ).catch((e) => warn(String(e)))
                          }
                        >
                          Download delivered output
                        </button>
                        {idx === 2 && <Preview mission={m} />}
                      </>
                    )}
                  </section>
                )}
                <label>
                  Name
                  <input
                    maxLength={24}
                    value={d.names[idx]}
                    onChange={(e) =>
                      update({
                        names: d.names.map((s, i) =>
                          i === idx ? e.target.value : s,
                        ),
                      })
                    }
                  />
                </label>
                <label>
                  Outfit
                  <input
                    type="color"
                    value={d.palette[idx]}
                    onChange={(e) =>
                      update({
                        palette: d.palette.map((s, i) =>
                          i === idx ? e.target.value : s,
                        ),
                      })
                    }
                  />
                </label>
                {d.jobs.map((j) =>
                  j.log
                    .filter(
                      (e) =>
                        e.id === idx ||
                        (e.kind === "workstation" && e.role === idx),
                    )
                    .map((e) => (
                      <article key={j.key + (e.seq ?? e.time)}>
                        {j.title}
                        <p>{e.info}</p>
                      </article>
                    )),
                )}
                {newBtn}
              </>
            )}
            {page === "Projects" && (
              <>
                {newBtn}
                {d.jobs.map((j) => (
                  <button
                    key={j.key}
                    onClick={() => {
                      update({ jobs: [j, ...d.jobs.filter((x) => x !== j)] });
                      open("Plan");
                    }}
                  >
                    {j.title} · {j.state}
                  </button>
                ))}
              </>
            )}
            {page === "Company Brain" && (
              <>
                <label>
                  Company objectives and notes
                  <textarea
                    rows={5}
                    maxLength={1000}
                    value={d.notes}
                    onChange={(e) => update({ notes: e.target.value })}
                  />
                </label>
                <p>Saved on this device. New missions take a snapshot.</p>
                <Knowledge server={server} jobs={d.jobs} />
                {server && (
                  <>
                    <button
                      onClick={() => saveBrain().catch((e) => warn(String(e)))}
                    >
                      Save to server · version {memory.version}
                    </button>
                    {memory.notes !== d.notes && memory.version > 0 && (
                      <details>
                        <summary>Review saved notes</summary>
                        <p>{memory.notes}</p>
                        <button onClick={() => update({ notes: memory.notes })}>
                          Use saved version
                        </button>
                      </details>
                    )}
                  </>
                )}
                {d.jobs.map((j) => (
                  <article key={j.key}>
                    {j.title}
                    <p>{j.goal}</p>
                  </article>
                ))}
              </>
            )}
            {page === "Settings" && (
              <>
                <label>
                  Company name
                  <input
                    maxLength={50}
                    value={d.company}
                    onChange={(e) =>
                      e.target.value.trim() &&
                      update({ company: e.target.value })
                    }
                  />
                </label>
                <p>
                  {d.company} · {xp} XP ·{" "}
                  {xp ? "First delivery unlocked" : "Earn 100 XP per delivery"}
                </p>
                <label>
                  Graphics
                  <select
                    value={d.quality}
                    onChange={(e) => update({ quality: +e.target.value })}
                  >
                    {["Low", "Medium", "High"].map((x, i) => (
                      <option value={i} key={x}>
                        {x}
                      </option>
                    ))}
                  </select>
                </label>
                <button onClick={() => update({ festive: !d.festive })}>
                  Snow & lights · {d.festive ? "On" : "Off"}
                </button>
                <p>
                  {api
                    ? "Live server available"
                    : server
                      ? "Local tools available · AI provider unavailable"
                      : "Demo only · server unavailable"}
                </p>
              </>
            )}
            {page === "Founder Inbox" && (
              <>
                {inbox.length === 0 && (
                  <p>
                    No pending decisions. Independent work continues without
                    interruption.
                  </p>
                )}
                {inbox.map((j) => (
                  <article key={j.key}>
                    <small>
                      {j.title} · {j.state}
                    </small>
                    {j.decision && j.state !== "Approval" ? (
                      <>
                        <h3>Mia · Campaign identity</h3>
                        <p>{j.decision.question}</p>
                        <p>
                          Held ·{" "}
                          {j.decision.affected
                            .map((i) => taskNames[i])
                            .join(", ")}
                        </p>
                        <small>
                          {j.state === "Paused"
                            ? "Your manual pause stays in effect."
                            : "Other ready work continues."}{" "}
                          Your choice sets both the mark and the page palette.
                        </small>
                        {Object.entries(j.decision.options).map(([k, v]) => (
                          <button key={k} onClick={() => choose(j, k)}>
                            <b
                              className="dot"
                              style={{
                                background:
                                  k === "midnight" ? "#a3e6d0" : "#edc27e",
                              }}
                            />
                            {v}
                          </button>
                        ))}
                      </>
                    ) : (
                      <p>
                        {j.state === "Approval"
                          ? "Olivia needs approval for " +
                            j.people +
                            " guests and ₹" +
                            j.budget
                          : j.log.at(-1)?.info}
                      </p>
                    )}
                    <button
                      onClick={() => {
                        update({ jobs: [j, ...d.jobs.filter((x) => x !== j)] });
                        open("Plan");
                      }}
                    >
                      Review dependencies and options
                    </button>
                  </article>
                ))}
                {newBtn}
              </>
            )}
            {["Plan", "Quality Court", "Replay", "Deliverables"].includes(
              page,
            ) &&
              (!m ? (
                <>{newBtn}</>
              ) : (
                <>
                  <h3>{m.title}</h3>
                  <small>
                    {m.state} · {m.people} guests · ₹{m.budget}
                  </small>
                  {page === "Plan" && (
                    <button onClick={() => open("Replay")}>
                      Mission Replay
                    </button>
                  )}
                  {page === "Plan" && !!m.knowledge?.length && (
                    <details>
                      <summary>Approved context · {m.knowledge.length}</summary>
                      {m.knowledge.map((f) => (
                        <p key={f.at}>
                          {f.category} · {f.text}
                        </p>
                      ))}
                    </details>
                  )}
                  {page === "Plan" &&
                    m.decision &&
                    m.state !== "Approval" &&
                    m.state !== "Cancelled" && (
                      <button onClick={() => open("Founder Inbox")}>
                        Resolve design decision
                      </button>
                    )}
                  {page === "Deliverables" &&
                    (!m.category || m.category === "event") && (
                      <Documents key={m.key} m={m} commit={resumeJob} />
                    )}
                  {page === "Quality Court" && (
                    <>
                      <Court m={m} />
                      <button onClick={() => open("Replay")}>
                        Inspect recorded handoffs
                      </button>
                    </>
                  )}
                  {page === "Plan" && (
                    <>
                      <p>{m.goal}</p>
                      {!!m.stale?.length && (
                        <p>
                          Stale · {m.stale.map((i) => taskNames[i]).join(" · ")}
                        </p>
                      )}
                      {m.live && <p>{m.plan?.summary}</p>}
                      {m.offline && (
                        <button onClick={() => run(m.key)}>
                          Offline · reconnect
                        </button>
                      )}
                      {[0, 1, 3, 4, 2, 5].map((i) => (
                        <article key={i}>
                          <b>
                            {done.includes(i) ? "✓ " : ""}
                            {d.names[i]} · {taskNames[i]}
                          </b>
                          <p>
                            {(m.plan?.tasks[i].needs ?? deps[i]).length
                              ? "Needs " +
                                (m.plan?.tasks[i].needs ?? deps[i])
                                  .map((x) => d.names[x])
                                  .join(", ")
                              : "Starts after approval"}
                          </p>
                          {m.live && <p>{m.plan?.tasks[i].objective}</p>}
                          {m.live
                            ? m.results?.[i]
                            : replay(m.log).rows.find((e) => e.id === i)?.info}
                        </article>
                      ))}
                      {missing.length > 0 && m.state === "Approval" && (
                        <>
                          <p>Hire these required specialists</p>
                          {gapDetails}
                          {cards(missing)}
                        </>
                      )}
                      {m.state === "Approval" && report && (
                        <Preflight report={report} live={m.live} names={d.names}
                          acknowledged={acknowledged} onAcknowledge={value => acknowledge(value ? acknowledgementKey : "")}
                          rosterChanged={rosterChanged} onRevise={revisePreflight} />
                      )}
                      {m.state === "Approval" && (
                        <button
                          className="primary"
                          disabled={!!missing.length || locked || preflightDenied}
                          onClick={() => control("Running")}
                        >
                          <Check /> Approve & start
                        </button>
                      )}
                      {m.state === "Running" && (
                        <button onClick={() => control("Paused")}>Pause</button>
                      )}
                      {m.state === "Paused" && (
                        <button onClick={() => control("Running")}>
                          Resume
                        </button>
                      )}
                      {!["Cancelled", "Delivered"].includes(m.state) && (
                        <button onClick={() => control("Cancelled")}>
                          Cancel mission
                        </button>
                      )}
                      {m.state === "Blocked" && (
                        <>
                          <p>{m.log.at(-1)?.info}</p>
                          <button
                            onClick={() => {
                              edit({
                                title: m.title,
                                people: m.people,
                                budget: m.budget,
                                goal: m.goal,
                                notes: m.notes,
                              });
                              open("New mission");
                            }}
                          >
                            Revise as new mission
                          </button>
                        </>
                      )}
                      {m.state === "Delivered" && (
                        <button onClick={() => open("Deliverables")}>
                          Open delivery
                        </button>
                      )}
                    </>
                  )}
                  {page === "Quality Court" && (
                    <p>
                      {(m.live
                        ? m.review
                        : replay(m.log).rows.find((e) => e.id === 5)?.info) ||
                        (m.state === "Blocked"
                          ? m.log.at(-1)?.info
                          : "Review pending")}
                    </p>
                  )}
                  {page === "Replay" && (
                    <>
                      <input
                        aria-label="Event"
                        type="range"
                        min={0}
                        max={m.log.length - 1}
                        value={cursor}
                        onChange={(e) => seek(+e.target.value)}
                      />
                      <Player m={m} cursor={cursor} seek={seek} />
                      {m.live && (
                        <a
                          href={projectUrl(m.key) + "/audit"}
                          download="audit.json"
                        >
                          Download server audit
                        </a>
                      )}
                      {timeline(cursor + 1)}
                    </>
                  )}
                  {page === "Deliverables" &&
                    (m.state === "Delivered" ? (
                      <>
                        {(m.live
                          ? (m.files ?? [])
                          : [
                              "bundle.zip",
                              "budget.xlsx",
                              "report.docx",
                              "brand.svg",
                              "index.html",
                            ]
                        ).map((file) => (
                          <button
                            key={file}
                            onClick={() =>
                              deliver(m, file).catch(() =>
                                warn(
                                  "Download failed. Retry after checking connectivity.",
                                ),
                              )
                            }
                          >
                            <Download size={17} />
                            {file}
                          </button>
                        ))}
                        <Preview key={m.key} mission={m} />
                      </>
                    ) : (
                      <button onClick={() => open("Plan")}>
                        View pending plan
                      </button>
                    ))}
                </>
              ))}
            {error && <p role="alert">{error}</p>}
          </motion.section>
        </div>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(
  <HashRouter>
    <App />
  </HashRouter>,
);
