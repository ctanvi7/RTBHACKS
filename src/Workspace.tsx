import { useState, useEffect } from "react";
import {
  type Mission,
  type Fact,
  steps,
  staff,
  entry,
  demoImpact,
  replay,
} from "./mission";
import { checked, projectUrl } from "./server";
import { deliver } from "./files";

export async function post(url: string, body: unknown) {
  return (
    await checked(
      await fetch(url, {
        method: "POST",
        body: JSON.stringify(body),
        headers: { "Content-Type": "application/json" },
      }),
    )
  ).json();
}
export function Knowledge({
  server,
  jobs,
}: {
  server: boolean;
  jobs: Mission[];
}) {
  const [facts, set] = useState<Fact[]>([]),
    [error, warn] = useState(""),
    [category, kind] = useState("brand");
  const url = "/api/v1/knowledge";
  useEffect(() => {
    if (server)
      fetch(url)
        .then(checked)
        .then((r) => r.json())
        .then(set)
        .catch((e) => warn(String(e)));
  }, [server]);
  if (!server)
    return (
      <p>
        Approved research and decision history require the local agent server.
      </p>
    );
  return (
    <section className="workbench">
      <h3>Approved knowledge</h3>
      <p>
        The newest matching entry per category travels with the next plan. Leave
        topics empty for company-wide guidance.
      </p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          const form = e.currentTarget;
          try {
            set(await post(url, Object.fromEntries(new FormData(form))));
            form.reset();
            kind("brand");
            warn("");
          } catch (err) {
            warn(String(err));
          }
        }}
      >
        <label>
          Category
          <select
            name="category"
            value={category}
            onChange={(e) => kind(e.target.value)}
          >
            <option value="brand">Brand guidelines</option>
            <option value="objective">Company objective</option>
            <option value="preference">Preference</option>
            <option value="research">Reviewed research</option>
          </select>
        </label>
        {category === "research" ? (
          <label>
            Verified project
            <select required name="project">
              <option value="">Select a delivery</option>
              {jobs
                .filter((j) => j.live && j.state === "Delivered")
                .map((j) => (
                  <option key={j.key} value={j.key}>
                    {j.title} · {j.key.slice(0, 6)}
                  </option>
                ))}
            </select>
            Only the reviewed activity list and source are imported.
          </label>
        ) : (
          <label>
            Guidance
            <textarea
              required
              name="text"
              maxLength={400}
              placeholder={
                category === "brand"
                  ? "Midnight or Evergreen. Add a new line with Tagline: …"
                  : category === "preference"
                    ? "Budget first"
                    : "Which outcome matters?"
              }
            />
          </label>
        )}
        <label>
          Match any topic
          <input name="topic" maxLength={60} placeholder="college charity" />
        </label>
        <button className="primary">Approve for future missions</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {facts
        .slice()
        .reverse()
        .map((f) => (
          <article key={f.id}>
            <small>
              {f.category} · {f.topic || "Company"} ·{" "}
              {new Date(f.at).toLocaleDateString()}
            </small>
            <p>{f.text}</p>
            {f.project && (
              <small>
                From {jobs.find((j) => j.key === f.project)?.title ?? f.project}
              </small>
            )}
            <button
              onClick={async () => {
                try {
                  set(
                    await (
                      await checked(
                        await fetch(url + "/" + f.id, { method: "DELETE" }),
                      )
                    ).json(),
                  );
                } catch (e) {
                  warn(String(e));
                }
              }}
            >
              Remove from future plans
            </button>
          </article>
        ))}
    </section>
  );
}

export function Documents({
  m,
  commit,
}: {
  m: Mission;
  commit: (j: Mission) => void;
}) {
  const [budget, cost] = useState(m.budget),
    [people, guests] = useState(m.people),
    [preview, set] = useState<string[]>(),
    [error, warn] = useState(""),
    [busy, lock] = useState(false);
  async function change(apply: boolean) {
    lock(true);
    warn("");
    try {
      if (m.live) {
        const data = await post(projectUrl(m.key) + "/changes", {
          plan_hash: m.plan_hash,
          budget,
          people,
          apply,
        });
        if (apply) commit({ ...m, ...data });
        else set(data.files);
      } else {
        const stale = demoImpact(m, people, budget);
        if (!stale.length) throw Error("Change a constraint first.");
        if (!apply) set([...stale.map((i) => steps[i]), "Report and bundle"]);
        else
          commit({
            ...m,
            budget,
            people,
            stale,
            state: "Running",
            log: [
              ...m.log,
              {
                ...entry(-1, "Revised to " + people + " guests · ₹" + budget),
                kind: "approved",
                invalidated: stale,
              },
            ],
          });
      }
    } catch (e) {
      warn(String(e));
    } finally {
      lock(false);
    }
  }
  return (
    <section className="workbench">
      <h3>Living documents</h3>
      {m.state === "Delivered" && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            change(Boolean(preview));
          }}
        >
          <div className="row">
            {(["Budget", "Guests"] as const).map((label, i) => (
              <label key={label}>
                {label}
                <input
                  type="number"
                  min="1"
                  max="10000000"
                  required
                  disabled={busy}
                  value={(i ? people : budget) || ""}
                  onChange={(e) => {
                    set(undefined);
                    (i ? guests : cost)(+e.target.value);
                  }}
                />
              </label>
            ))}
          </div>
          {preview && (
            <article>
              Rebuild only<p>{preview.join(" · ")}</p>Earlier releases stay
              available.{" "}
              {m.mode === "openai" && "Revisions can incur model charges."}
            </article>
          )}
          <button disabled={busy} className="primary">
            {preview ? "Approve revisions" : "Preview impact"}
          </button>
        </form>
      )}
      {!!m.stale?.length && (
        <p>Stale · {m.stale.map((i) => steps[i]).join(" · ")}</p>
      )}
      {error && <p role="alert">{error}</p>}
      {m.versions?.map((v, i) => (
        <details key={v.at}>
          <summary>
            v{i + 1} · {v.people} guests · ₹{v.budget}
          </summary>
          <p>{new Date(v.at).toLocaleString()}</p>
          {m.live ? (
            Object.keys(v.files).map((name) => (
              <p key={name}>
                <a
                  href={
                    projectUrl(m.key) + "/files/" + name + "?version=" + (i + 1)
                  }
                  download={name}
                >
                  {name}
                </a>{" "}
                · {v.files[name].slice(0, 10)}{" "}
                {i > 0 && v.files[name] === m.versions![i - 1].files[name]
                  ? "· unchanged"
                  : ""}
              </p>
            ))
          ) : (
            <button
              onClick={() =>
                deliver(
                  {
                    ...m,
                    people: v.people,
                    budget: v.budget,
                    log: m.log.slice(0, v.count),
                  },
                  "bundle.zip",
                ).catch((e) => warn(String(e)))
              }
            >
              Export demo snapshot
            </button>
          )}
        </details>
      ))}
    </section>
  );
}

export function Court({ m }: { m: Mission }) {
  return (
    <>
      {m.reviews?.map((r, i) => (
        <details key={r.at} open={i === m.reviews!.length - 1}>
          <summary>
            Review {i + 1} · {r.issues.length ? "Changes requested" : "Passed"}{" "}
            · attempt {r.attempt}/3
          </summary>
          <small>
            {new Date(r.at).toLocaleString()} · {r.sha.slice(0, 12)}
          </small>
          {r.review && <p>Model review · {r.review}</p>}
          {r.issues.map((issue, n) => (
            <article key={n}>
              {staff[issue.target]} · {issue.correction}
            </article>
          ))}
          {r.checks.map((c) => (
            <p key={c.check}>
              {c.passed ? "✓" : "✕"} {staff[c.role]} · {c.check}
            </p>
          ))}
        </details>
      ))}
    </>
  );
}

export function Player({
  m,
  cursor,
  seek,
}: {
  m: Mission;
  cursor: number;
  seek: (n: number) => void;
}) {
  const [play, start] = useState(false),
    [speed, rate] = useState(1),
    [agent, filter] = useState("");
  const events = m.log.map((row, i) => ({
    ...row,
    i,
    label: row.actor || staff[row.id] || "Mission",
  }));
  const matches = events.filter((e) => !agent || e.label === agent);
  const next = matches.find((e) => e.i > cursor);
  useEffect(() => {
    if (!play) return;
    if (!next) {
      start(false);
      return;
    }
    const timer = setTimeout(() => seek(next.i), 1200 / speed);
    return () => clearTimeout(timer);
  }, [play, speed, cursor, next?.i]);
  const frame = replay(m.log, cursor + 1);
  return (
    <section className="workbench">
      <p>
        {frame.done.length}/6 outputs ·{" "}
        {frame.active.map((i) => staff[i]).join(", ") ||
          "No active assignments"}
      </p>
      <div className="row">
        <button
          onClick={() => {
            if (!next && !play) seek(matches[0].i);
            start(!play);
          }}
        >
          {play ? "Pause replay" : "Play"}
        </button>
        <select
          aria-label="Speed"
          value={speed}
          onChange={(e) => rate(+e.target.value)}
        >
          {[0.5, 1, 2, 4].map((s) => (
            <option key={s} value={s}>
              {s}×
            </option>
          ))}
        </select>
        <select
          aria-label="Filter replay"
          value={agent}
          onChange={(e) => {
            filter(e.target.value);
            seek(events.find((x) => x.label === e.target.value)?.i ?? 0);
          }}
        >
          <option value="">All actors</option>
          {[...new Set(events.map((e) => e.label))].map((a) => (
            <option key={a}>{a}</option>
          ))}
        </select>
      </div>
      <select
        aria-label="Jump to event"
        value={cursor}
        onChange={(e) => seek(+e.target.value)}
      >
        {matches.map((e) => (
          <option key={e.i} value={e.i}>
            {e.i + 1} · {e.label} · {e.kind || e.info.slice(0, 36)}
          </option>
        ))}
      </select>
      <button onClick={() => seek(next?.i ?? matches[0].i)}>
        Next event · {cursor + 1}/{events.length}
      </button>
    </section>
  );
}
