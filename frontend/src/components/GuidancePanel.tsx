import type { Guidance, MatchEntry } from "../lib/api";

interface Props {
  guidance: Guidance | null;
  match: MatchEntry | null;
}

export default function GuidancePanel({ guidance, match }: Props) {
  return (
    <div>
      {match && (
        <div className="banner info" style={{ marginBottom: 14 }}>
          <strong>Capsule hit</strong> · match_score{" "}
          <span className="mono">{match.match_score.toFixed(2)}</span>
          <div className="small muted" style={{ marginTop: 6 }}>{match.reason}</div>
        </div>
      )}
      {guidance ? (
        <>
          <div className="lab" style={{ fontSize: 11, color: "var(--muted)", marginBottom: 6 }}>
            COMPILED GUIDANCE (injected into agent)
          </div>
          <div className="guidance-box mono">{guidance.text}</div>
          <div className="lab" style={{ fontSize: 11, color: "var(--muted)", margin: "14px 0 6px" }}>
            SAFETY RULES (always preserved)
          </div>
          {guidance.safety_rules.map((r, i) => (
            <div key={i} className="safety-rule small">⛔ {r}</div>
          ))}
        </>
      ) : (
        <div className="empty">Compile guidance from a matched capsule.</div>
      )}
    </div>
  );
}
