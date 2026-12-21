import type { Intelligence, Severity } from "./intelligence";
const labels: Record<Severity,string> = {blocking:"Blocking issues",warning:"Warnings",info:"Observations"};
export function Preflight({report, live, names, acknowledged, onAcknowledge, rosterChanged, onRevise}: {
  report: Intelligence; live: boolean; names: string[]; acknowledged: boolean;
  onAcknowledge: (value: boolean) => void; rosterChanged: boolean; onRevise: () => void;
}) {
  const status = report.status === "ready" ? "Ready" : report.status === "review" ? "Review required" : "Blocked";
  return <section className={`preflight preflight-${report.status}`} aria-label="Mission Preflight Intelligence">
    <header><div><small>{live ? "Server-persisted analysis" : "Local demo analysis"}</small><h3>Mission Preflight Intelligence</h3></div><strong className="preflight-status">{status}</strong></header>
    <p>{report.summary}</p>
    {(["blocking","warning","info"] as const).map(severity => {
      const facts = report.findings.filter(f => f.severity === severity);
      if (!facts.length) return null;
      return <div className={`preflight-group preflight-${severity}`} key={severity}>
        <h4>{labels[severity]} ({facts.length})</h4>
        {facts.map((f, i) => <details key={f.code + i}>
          <summary>{f.title}</summary><p>{f.explanation}</p>
          {f.affected_agents.length > 0 && <p><b>Affected agents:</b> {f.affected_agents.map(id => names[id] ?? `Agent ${id}`).join(", ")}</p>}
          {f.affected_tasks.length > 0 && <p><b>Task IDs:</b> {f.affected_tasks.join(", ")}</p>}
          <b>Evidence</b><ul>{f.evidence.map((e,j) => <li key={j}>{e}</li>)}</ul>
          <p><b>Correction:</b> {f.correction}</p>
        </details>)}
      </div>;
    })}
    {report.status === "blocked" && <p role="alert">Execution is blocked. Correct the findings and generate a fresh plan.</p>}
    {rosterChanged && <p role="alert">Your roster changed. Review a fresh plan before approving.</p>}
    {report.status === "review" && !rosterChanged && <label className="preflight-ack">
      <input type="checkbox" checked={acknowledged} onChange={e => onAcknowledge(e.target.checked)}/>
      <span>I acknowledge the warnings on this specific report.</span>
    </label>}
    {(report.status === "blocked" || rosterChanged || report.status === "review") &&
      <button type="button" onClick={onRevise}>Revise &amp; review a fresh plan</button>}
  </section>;
}
