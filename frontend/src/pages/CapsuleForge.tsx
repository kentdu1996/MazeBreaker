import { useState } from "react";
import type { Capsule, RunResult } from "../lib/api";
import CapsuleCard from "../components/CapsuleCard";

interface Props {
  baselineRun: RunResult;
  capsule: Capsule | null;
  published: boolean;
  busy: boolean;
  onGenerate: () => void;
  onGovern: (owner: string, level: string) => void;
  onPublish: () => void;
}

export default function CapsuleForge({
  baselineRun,
  capsule,
  published,
  busy,
  onGenerate,
  onGovern,
  onPublish,
}: Props) {
  const [owner, setOwner] = useState("alex@company.com");
  const [level, setLevel] = useState("human_confirmed");

  return (
    <div className="grid cols-3">
      <div className="card">
        <h3>Evidence from baseline trace</h3>
        <div className="muted small">Distilled from {baselineRun.summary.run_id}</div>
        <div className="divider" />
        <div className="cap-field">
          <div className="lab">Wrong turns ({baselineRun.summary.wrong_turns + baselineRun.summary.dead_ends})</div>
          {baselineRun.steps
            .filter((s) => s.status === "wrong_turn" || s.status === "dead_end")
            .map((s) => (
              <div key={s.step_id} className="small" style={{ marginBottom: 4 }}>
                <span className={`s-${s.status}`}>#{s.index}</span> {s.action} → {s.target}{" "}
                <span className="muted">({s.failure_label})</span>
              </div>
            ))}
        </div>
        <div className="cap-field">
          <div className="lab">Human corrections ({baselineRun.corrections.length})</div>
          {baselineRun.corrections.map((c) => (
            <div key={c.correction_id} className="small" style={{ marginBottom: 6 }}>
              ✋ <strong>#{c.step_index}</strong> {c.instruction}
              <div className="muted">→ {c.derived_field} · {c.verification_level} (candidate)</div>
            </div>
          ))}
        </div>
        {!capsule && (
          <button className="btn block gold" disabled={busy} onClick={onGenerate}>
            {busy ? "Distilling…" : "⚗ Distill into capsule"}
          </button>
        )}
      </div>

      <div className="card">
        <h3>Capsule draft</h3>
        {capsule ? <CapsuleCard capsule={capsule} /> : <div className="empty">Distill the baseline trace to forge a capsule.</div>}
      </div>

      <div className="card">
        <h3>Governance & EvoMap</h3>
        {capsule ? (
          <>
            <div className="gov-grid">
              <div className="gv"><div className="gk">owner</div><div className="gvv">{capsule.owner}</div></div>
              <div className="gv"><div className="gk">verification</div><div className="gvv">{capsule.verification_level}</div></div>
              <div className="gv"><div className="gk">permission</div><div className="gvv mono" style={{ fontSize: 11 }}>{capsule.permission_scope}</div></div>
              <div className="gv"><div className="gk">validity</div><div className="gvv mono" style={{ fontSize: 11 }}>{capsule.validity?.slice(0, 10)}</div></div>
              <div className="gv"><div className="gk">confidence</div><div className="gvv">{capsule.confidence}</div></div>
              <div className="gv"><div className="gk">status</div><div className="gvv">{capsule.status}</div></div>
            </div>

            <label>Assign owner</label>
            <input value={owner} onChange={(e) => setOwner(e.target.value)} />
            <label>Promote verification level</label>
            <select value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="observation">observation (weak hint)</option>
              <option value="reproduced">reproduced (normal)</option>
              <option value="human_confirmed">human_confirmed (preferred)</option>
              <option value="enforced">enforced (must follow)</option>
            </select>
            <div className="btn-row">
              <button className="btn ghost" disabled={busy} onClick={() => onGovern(owner, level)}>
                ✓ Confirm governance
              </button>
            </div>

            <div className="divider" />
            <div className="lab">Rollback signals</div>
            <ul className="cap-list">{capsule.rollback_signal.map((r, i) => <li key={i}>{r}</li>)}</ul>

            <div className="btn-row">
              <button className="btn ghost" disabled>💾 Save locally</button>
              <button className="btn green" disabled={busy || published} onClick={onPublish}>
                {published ? "✓ Published to EvoMap" : "↑ Publish to EvoMap (mock)"}
              </button>
            </div>
            {published && <div className="small" style={{ color: "var(--green)", marginTop: 8 }}>Capsule is live on Mock EvoMap and retrievable by other agents.</div>}
          </>
        ) : (
          <div className="empty">Governance fields appear after distillation.</div>
        )}
      </div>
    </div>
  );
}
