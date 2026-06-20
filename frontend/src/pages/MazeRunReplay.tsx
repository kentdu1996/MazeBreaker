import { useEffect, useMemo, useRef, useState } from "react";
import type { RunResult, TraceStep } from "../lib/api";
import StepTimeline from "../components/StepTimeline";
import BrowserMock from "../components/BrowserMock";

interface Props {
  run: RunResult;
  title: string;
  autoPlay?: boolean;       // start animating on mount (pitch mode)
  onDone?: () => void;      // fired once playback reaches the last step
}

const LEGEND = [
  ["progress", "progress"],
  ["wrong_turn", "wrong turn"],
  ["dead_end", "dead end"],
  ["recovery", "recovery"],
  ["high_risk", "high risk"],
  ["success", "success"],
];

const SPEEDS = [
  { label: "0.5x", ms: 900 },
  { label: "1x", ms: 480 },
  { label: "2x", ms: 260 },
  { label: "4x", ms: 130 },
];

function liveMetrics(steps: TraceStep[]) {
  return {
    steps: steps.length,
    wrong_turns: steps.filter((s) => s.status === "wrong_turn").length,
    dead_ends: steps.filter((s) => s.status === "dead_end").length,
    human_takeovers: steps.filter((s) => s.human_takeover).length,
    high_risk: steps.filter((s) => s.status === "high_risk").length,
  };
}

export default function MazeRunReplay({ run, title, autoPlay = false, onDone }: Props) {
  const total = run.steps.length;
  // cursor = number of steps revealed (1..total). Manual viewing starts fully
  // revealed; pitch mode starts at the first step and animates forward.
  const [cursor, setCursor] = useState(autoPlay ? 1 : total);
  const [playing, setPlaying] = useState(autoPlay);
  const [speedMs, setSpeedMs] = useState(autoPlay ? 260 : 480);
  const [manualSel, setManualSel] = useState<number | null>(null);
  const doneRef = useRef(false);

  const revealed = run.steps.slice(0, cursor);
  const headStep = run.steps[cursor - 1] || null;
  // While playing, the diagnosis panel follows the playhead; a manual click pins it.
  const shownIndex = manualSel ?? headStep?.index ?? null;
  const shownStep = run.steps.find((s) => s.index === shownIndex) || headStep;

  const m = useMemo(() => liveMetrics(revealed), [cursor, run.run_id]);
  const s = run.summary;

  // Playback timer.
  useEffect(() => {
    if (!playing) return;
    if (cursor >= total) {
      setPlaying(false);
      return;
    }
    const id = setTimeout(() => setCursor((c) => Math.min(total, c + 1)), speedMs);
    return () => clearTimeout(id);
  }, [playing, cursor, total, speedMs]);

  // Fire onDone exactly once when we reach the end.
  useEffect(() => {
    if (cursor >= total && !doneRef.current) {
      doneRef.current = true;
      onDone?.();
    }
  }, [cursor, total, onDone]);

  // Auto-scroll the timeline to the playhead.
  const timelineRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = timelineRef.current?.querySelector(".tl-step:last-child");
    el?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [cursor]);

  function restart() {
    doneRef.current = false;
    setManualSel(null);
    setCursor(1);
    setPlaying(true);
  }
  function togglePlay() {
    if (cursor >= total) {
      restart();
      return;
    }
    setPlaying((p) => !p);
  }
  function stepOnce() {
    setPlaying(false);
    setManualSel(null);
    setCursor((c) => Math.min(total, c + 1));
  }

  const atEnd = cursor >= total;
  const pct = Math.round((cursor / total) * 100);

  return (
    <div>
      <div className="banner info" style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
        <strong>{title}</strong>
        <span className="muted">{s.target_site}</span>
        {s.runtime_used && <span className="pill small">runtime: {s.runtime_used}</span>}
      </div>

      {/* Player controls + live metrics */}
      <div className="card" style={{ marginBottom: 16, padding: "14px 18px" }}>
        <div className="player-bar">
          <div className="player-controls">
            <button className="btn ghost sm" onClick={restart} title="Restart">⏮</button>
            <button className="btn sm" onClick={togglePlay}>
              {atEnd ? "↻ Replay" : playing ? "⏸ Pause" : "▶ Play"}
            </button>
            <button className="btn ghost sm" onClick={stepOnce} disabled={atEnd} title="Step">⏭</button>
            <div className="speeds">
              {SPEEDS.map((sp) => (
                <button
                  key={sp.label}
                  className={`chip ${speedMs === sp.ms ? "on" : ""}`}
                  onClick={() => setSpeedMs(sp.ms)}
                >
                  {sp.label}
                </button>
              ))}
            </div>
            <div className="play-count mono">
              step {cursor}/{total}
            </div>
          </div>
          <div className="live-metrics">
            <span className="lm"><b>{m.steps}</b> steps</span>
            <span className="lm" style={{ color: "var(--orange)" }}><b>{m.wrong_turns}</b> wrong</span>
            <span className="lm" style={{ color: "var(--red)" }}><b>{m.dead_ends}</b> dead</span>
            <span className="lm" style={{ color: "var(--gold)" }}><b>{m.human_takeovers}</b> takeover</span>
            <span className="lm" style={{ color: "var(--purple)" }}><b>{m.high_risk}</b> risk</span>
          </div>
        </div>
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${pct}%` }} />
        </div>
      </div>

      <div className="grid cols-replay">
        <div className="card">
          <h3>Browser view</h3>
          <BrowserMock site={s.target_site} step={shownStep} />
          {headStep && (
            <div className="now-playing mono small">
              ▸ #{headStep.index} {headStep.action}{headStep.target ? ` → ${headStep.target}` : ""}
            </div>
          )}
          <div className="legend">
            {LEGEND.map(([k, label]) => (
              <span key={k}><i className={`bg-${k}`} /> {label}</span>
            ))}
          </div>
        </div>

        <div className="card">
          <h3>Step timeline (the path through the maze)</h3>
          <div ref={timelineRef}>
            <StepTimeline steps={revealed} selected={shownIndex} onSelect={(i) => { setManualSel(i); }} />
          </div>
        </div>

        <div className="card">
          <h3>Step diagnosis</h3>
          {shownStep ? (
            <>
              <div className="kv">
                <div className="k">index</div><div>#{shownStep.index}</div>
                <div className="k">action</div><div>{shownStep.action}{shownStep.target ? ` → ${shownStep.target}` : ""}</div>
                <div className="k">status</div><div className={`s-${shownStep.status}`}>{shownStep.status}</div>
                <div className="k">label</div><div>{shownStep.failure_label}</div>
                <div className="k">risk</div><div>{shownStep.risk_level}</div>
                <div className="k">observation</div><div>{shownStep.observation}</div>
                <div className="k">result</div><div>{shownStep.result}</div>
                {shownStep.reasoning && (<><div className="k">reasoning</div><div className="muted">{shownStep.reasoning}</div></>)}
              </div>
              {shownStep.human_takeover && (
                <div className="banner warn" style={{ marginTop: 14 }}>
                  ✋ <strong>Human correction captured</strong>
                  <div style={{ marginTop: 6 }}>{shownStep.correction}</div>
                  <div className="small muted" style={{ marginTop: 6 }}>
                    → becomes candidate capsule evidence (verification: observation, owner sign-off required)
                  </div>
                </div>
              )}
              {shownStep.status === "high_risk" && (
                <div className="banner warn" style={{ marginTop: 14 }}>
                  ⛔ Learning candidate: safety boundary. This becomes an enforced safety rule in the capsule.
                </div>
              )}
            </>
          ) : (
            <div className="empty">Press play to watch the agent move.</div>
          )}
        </div>
      </div>
    </div>
  );
}
