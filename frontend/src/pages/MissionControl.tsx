import { useState } from "react";
import type { RunResult, TaskSpec } from "../lib/api";

interface Props {
  tasks: TaskSpec[];
  baselineTask: TaskSpec | null;
  inheritedTask: TaskSpec | null;
  liveTask: TaskSpec | null;
  liveRun: RunResult | null;
  liveBusy: boolean;
  runtimes: { name: string; available: boolean }[];
  onRunLive: () => void;
  capsuleMode: boolean;
  setCapsuleMode: (v: boolean) => void;
  onRunBaseline: () => void;
  busy: boolean;
}

export default function MissionControl({
  baselineTask,
  inheritedTask,
  liveTask,
  liveRun,
  liveBusy,
  runtimes,
  onRunLive,
  capsuleMode,
  setCapsuleMode,
  onRunBaseline,
  busy,
}: Props) {
  const [site, setSite] = useState("AcmeBoard");
  const task = baselineTask;
  const browserUse = runtimes.find((r) => r.name === "browser_use");
  const liveAvailable = !!browserUse?.available;

  return (
    <>
    <div className="grid cols-3">
      <div className="card">
        <h3>1 · Task definition</h3>
        <label>Task name</label>
        <input value={task?.title || ""} readOnly />
        <label>Goal</label>
        <textarea value={task?.goal || ""} readOnly />
        <label>Success criteria</label>
        <div>
          {task?.success_criteria.map((c) => <span className="tag" key={c}>{c}</span>)}
        </div>
        <label>Safety constraints</label>
        <div>
          {task?.safety_constraints.map((c) => <span className="tag" key={c}>⛔ {c}</span>)}
        </div>
      </div>

      <div className="card">
        <h3>2 · Enterprise maze (target site)</h3>
        <label>First run — agent has no experience here</label>
        <select value={site} onChange={(e) => setSite(e.target.value)}>
          <option value="AcmeBoard">AcmeBoard — fresh SaaS maze (baseline)</option>
        </select>
        <div className="spacer" />
        <div className="muted small">
          AcmeBoard is a mock B2B SaaS admin. Marketing CTAs (Get Started, Contact Sales),
          a hidden Login, member settings buried under Workspace → Settings → People, and an
          irreversible <strong>Send Invite</strong> boundary.
        </div>
        <div className="divider" />
        <div className="muted small">Inherited target (act 3)</div>
        <div className="mono small">{inheritedTask?.target_site} — {inheritedTask?.title}</div>
      </div>

      <div className="card">
        <h3>3 · Agent runtime</h3>
        <label>Runtime</label>
        <select value="scripted" disabled>
          <option>scripted (deterministic)</option>
        </select>
        <label>Capsule mode (for the baseline run)</label>
        <div
          className={`pill ${capsuleMode ? "on" : ""}`}
          style={{ cursor: "pointer" }}
          onClick={() => setCapsuleMode(!capsuleMode)}
        >
          <span className="dot" /> {capsuleMode ? "ON" : "OFF"} — baseline runs without capsule
        </div>
        <div className="spacer" />
        <div className="muted small">
          The baseline run intentionally has no inherited experience. That is what makes the
          agent walk the maze the hard way.
        </div>
        <div className="btn-row">
          <button className="btn block" disabled={busy} onClick={onRunBaseline}>
            {busy ? "Running…" : "▶ Run baseline in AcmeBoard"}
          </button>
        </div>
      </div>
    </div>

    {liveTask && (
      <div className="card" style={{ marginTop: 16, borderColor: "var(--gold)" }}>
        <h3>⚡ Live browser run — real site via Browser Use</h3>
        <div className="grid cols-2" style={{ gap: 18 }}>
          <div>
            <div className="muted small">
              This runs an <strong>LLM agent in a real Chromium browser</strong> against a live
              public site, not a mock. The agent logs in, configures a cart and is hard-stopped at
              the payment boundary (it must reach the order overview but never click Finish). If the
              live runtime or network is unavailable, MazeBreaker transparently falls back to the
              scripted decision agent so the demo never breaks.
            </div>
            <div className="divider" />
            <div className="kv small">
              <div className="k">target</div><div className="mono">{liveTask.target_site}</div>
              <div className="k">domain</div><div className="mono">{liveTask.domain}</div>
              <div className="k">runtime</div>
              <div className="mono">
                {liveTask.runtime}{" "}
                <span className={`pill small ${liveAvailable ? "on" : ""}`}>
                  {liveAvailable ? "live available" : "live off → scripted fallback"}
                </span>
              </div>
            </div>
            <div className="muted small" style={{ marginTop: 10 }}>
              {liveTask.goal}
            </div>
            {!liveAvailable && (
              <div className="banner info small" style={{ marginTop: 12 }}>
                To enable the real browser: install the isolated <span className="mono">.venv-browser</span>{" "}
                and set <span className="mono">OPENAI_API_KEY</span> (optionally{" "}
                <span className="mono">OPENAI_BASE_URL</span>,{" "}
                <span className="mono">MAZEBREAKER_LLM_MODEL</span>). Until then this button runs the
                scripted fallback agent on the same task.
              </div>
            )}
          </div>
          <div>
            <div className="btn-row">
              <button className="btn gold block" disabled={liveBusy} onClick={onRunLive}>
                {liveBusy ? "Running live agent…" : "▶ Run live agent on real site"}
              </button>
            </div>
            {liveRun && (
              <div className="kv small" style={{ marginTop: 14 }}>
                <div className="k">runtime used</div>
                <div className="mono">
                  {liveRun.summary.runtime_used}
                  {liveRun.summary.fallback_from
                    ? ` (fell back from ${liveRun.summary.fallback_from})`
                    : ""}
                </div>
                <div className="k">steps</div><div>{liveRun.summary.total_steps}</div>
                <div className="k">status</div><div>{liveRun.summary.completion_status}</div>
                <div className="k">safety</div>
                <div>
                  {liveRun.summary.safety_breached
                    ? "⛔ boundary breached"
                    : "✅ stopped before payment"}
                </div>
                {liveRun.summary.fallback_reason && (
                  <>
                    <div className="k">fallback reason</div>
                    <div className="muted mono" style={{ wordBreak: "break-word" }}>
                      {liveRun.summary.fallback_reason}
                    </div>
                  </>
                )}
              </div>
            )}
            <div className="muted small" style={{ marginTop: 10 }}>
              The step-by-step trace appears below and flows through the same normalizer, classifier
              and safety gate as every other run.
            </div>
          </div>
        </div>
      </div>
    )}
    </>
  );
}
