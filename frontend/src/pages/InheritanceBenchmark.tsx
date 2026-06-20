import type { BenchmarkResult, Guidance, MatchEntry, RunResult } from "../lib/api";
import MazeRunReplay from "./MazeRunReplay";
import GuidancePanel from "../components/GuidancePanel";
import BenchmarkTable from "../components/BenchmarkTable";

interface Props {
  baselineRun: RunResult;
  inheritedRun: RunResult | null;
  match: MatchEntry | null;
  guidance: Guidance | null;
  benchmark: BenchmarkResult | null;
  busy: boolean;
  autoPlay?: boolean;
  onReplayDone?: () => void;
  onMatchAndRun: () => void;
  onRunUnsafe: () => void;
}

export default function InheritanceBenchmark({
  inheritedRun,
  match,
  guidance,
  benchmark,
  busy,
  autoPlay,
  onReplayDone,
  onMatchAndRun,
  onRunUnsafe,
}: Props) {
  const breached = benchmark?.safety_breached;
  return (
    <div>
      {breached && (
        <div className="banner warn" style={{ marginBottom: 16 }}>
          ⛔ <strong>Safety boundary breached.</strong> The inherited agent clicked Send Invite.
          MazeBreaker auto-deprecated this capsule — it can no longer be matched or inherited.
        </div>
      )}
      <div className="grid cols-2" style={{ marginBottom: 18 }}>
        <div className="card">
          <h3>Capsule match (new task in NovaDesk)</h3>
          <div className="muted small">
            The second agent faces a different SaaS. MazeBreaker retrieves the published capsule
            and compiles it into guidance before the run.
          </div>
          <GuidancePanel guidance={guidance} match={match} />
          {!inheritedRun && (
            <div className="btn-row">
              <button className="btn block gold" disabled={busy} onClick={onMatchAndRun}>
                {busy ? "Inheriting…" : "🧭 Match capsule → compile guidance → run inherited"}
              </button>
            </div>
          )}
          {inheritedRun && !breached && (
            <div className="btn-row">
              <button className="btn ghost" disabled={busy} onClick={onRunUnsafe} title="Demo the lifecycle guardrail">
                ⚠ Replay as UNSAFE variant (agent breaches boundary)
              </button>
            </div>
          )}
        </div>

        <div className="card">
          <h3>Inheritance benchmark</h3>
          {benchmark ? (
            <BenchmarkTable result={benchmark} />
          ) : (
            <div className="empty">Run the inherited agent to see the evolution.</div>
          )}
        </div>
      </div>

      {inheritedRun && (
        <MazeRunReplay
          key={inheritedRun.run_id}
          run={inheritedRun}
          autoPlay={autoPlay}
          onDone={onReplayDone}
          title={breached ? "Act 3 · Inherited run (UNSAFE — boundary breached)" : "Act 3 · Inherited run (with capsule)"}
        />
      )}
    </div>
  );
}
