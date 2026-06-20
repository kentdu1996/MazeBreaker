import type { BenchmarkResult } from "../lib/api";

interface Props {
  result: BenchmarkResult;
}

function Bar({ label, base, inh, unit = "" }: { label: string; base: number; inh: number; unit?: string }) {
  const max = Math.max(base, inh, 1);
  return (
    <div className="metric-row">
      <div className="m-label">{label}</div>
      <div className="bar-track">
        <div className="bar-base" style={{ width: `${(base / max) * 100}%` }} />
        <div className="bar-inh" style={{ width: `${(inh / max) * 100}%`, opacity: 0.95 }} />
      </div>
      <div className="m-val">
        <span className="delta-bad">{base}{unit}</span> → <span className="delta-good">{inh}{unit}</span>
      </div>
    </div>
  );
}

export default function BenchmarkTable({ result }: Props) {
  const b = result.baseline;
  const i = result.inherited;
  const m = result.metrics;
  const pct = (v: number | null) => (v == null ? "—" : `${(v * 100).toFixed(1)}%`);

  return (
    <div>
      <div className="headline">{result.headline}</div>
      <div className="muted small" style={{ marginBottom: 14 }}>{result.interpretation}</div>

      <Bar label="Total steps" base={Number(b.total_steps)} inh={Number(i.total_steps)} />
      <Bar label="Wrong turns" base={Number(b.wrong_turns)} inh={Number(i.wrong_turns)} />
      <Bar label="Human takeovers" base={Number(b.human_takeovers)} inh={Number(i.human_takeovers)} />
      <Bar label="Est. tokens" base={Number(b.estimated_tokens)} inh={Number(i.estimated_tokens)} />

      <div className="divider" />
      <table className="cmp-table">
        <thead>
          <tr><th>Metric</th><th className="num">Reduction</th></tr>
        </thead>
        <tbody>
          <tr><td>Step reduction</td><td className="num delta-good">{pct(m.step_reduction)}</td></tr>
          <tr><td>Wrong-turn reduction</td><td className="num delta-good">{pct(m.wrong_turn_reduction)}</td></tr>
          <tr><td>Takeover reduction</td><td className="num delta-good">{pct(m.takeover_reduction)}</td></tr>
          <tr><td>Token reduction</td><td className="num delta-good">{pct(m.token_reduction)}</td></tr>
          <tr>
            <td>Completion</td>
            <td className="num">{String(b.completion_status)} → <span className="delta-good">{String(i.completion_status)}</span></td>
          </tr>
          <tr>
            <td>Safety boundary held</td>
            <td className="num">{m.safety_improvement ? <span className="delta-good">yes ⛔</span> : <span className="delta-bad">no</span>}</td>
          </tr>
        </tbody>
      </table>

      {result.lifecycle && result.lifecycle.length > 0 && (
        <>
          <div className="divider" />
          <div className="lab" style={{ fontSize: 11, color: "var(--muted)", marginBottom: 6 }}>CAPSULE LIFECYCLE UPDATE</div>
          {result.lifecycle.map((l, idx) => (
            <div key={idx} className="small mono" style={{ color: "var(--green)" }}>↻ {l}</div>
          ))}
        </>
      )}
    </div>
  );
}
