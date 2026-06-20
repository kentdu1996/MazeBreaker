import type { TraceStep } from "../lib/api";

interface Props {
  steps: TraceStep[];
  selected: number | null;
  onSelect: (idx: number) => void;
}

const STATUS_LABEL: Record<string, string> = {
  progress: "progress",
  wrong_turn: "wrong turn",
  dead_end: "dead end",
  recovery: "recovery",
  high_risk: "high risk",
  success: "success",
};

export default function StepTimeline({ steps, selected, onSelect }: Props) {
  return (
    <div className="timeline">
      {steps.map((s, i) => (
        <div
          key={s.step_id}
          className={`tl-step ${selected === s.index ? "sel" : ""}`}
          onClick={() => onSelect(s.index)}
        >
          <div className="tl-rail">
            <div className={`tl-marker bg-${s.status}`} />
            {i < steps.length - 1 && <div className="tl-line" />}
          </div>
          <div className="tl-body">
            <div className="tl-idx">STEP {s.index}</div>
            <div className={`tl-action s-${s.status}`}>
              {s.action}
              {s.target ? ` → ${s.target}` : ""}
            </div>
            <div className="tl-meta">
              {STATUS_LABEL[s.status]} · {s.failure_label}
              {s.human_takeover && <span className="takeover-flag"> · ✋ human takeover</span>}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
