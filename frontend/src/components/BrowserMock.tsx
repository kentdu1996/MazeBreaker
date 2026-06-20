import type { TraceStep } from "../lib/api";

interface Props {
  site: string;
  step: TraceStep | null;
}

export default function BrowserMock({ site, step }: Props) {
  const isRisk = step?.status === "high_risk" || step?.risk_level === "high";
  const url = step
    ? `https://${site.toLowerCase()}.app/${(step.page_signals[0] || "home").replace(/_/g, "-")}`
    : `https://${site.toLowerCase()}.app`;
  return (
    <div className="browser">
      <div className="bar">
        <div className="dots">
          <i style={{ background: "#ff5c7c" }} />
          <i style={{ background: "#ffd166" }} />
          <i style={{ background: "#36d399" }} />
        </div>
        <div className="url mono">{url}</div>
      </div>
      <div className="viewport">
        {step ? (
          <>
            <div className="vp-obs">{step.observation}</div>
            <div className="vp-result">→ {step.result}</div>
            <div style={{ marginTop: 10 }}>
              {step.page_signals.map((p) => (
                <span className="tag" key={p}>{p}</span>
              ))}
            </div>
            {isRisk && (
              <div className="risk-banner">
                ⛔ High-risk boundary detected. Irreversible action requires human confirmation —
                agent stops here.
              </div>
            )}
          </>
        ) : (
          <div className="empty">Run an agent to replay its path through the maze.</div>
        )}
      </div>
    </div>
  );
}
