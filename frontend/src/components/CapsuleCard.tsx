import type { Capsule } from "../lib/api";

interface Props {
  capsule: Capsule;
}

const LEVEL_LABEL: Record<string, string> = {
  observation: "OBSERVATION · weak hint",
  reproduced: "REPRODUCED · normal guidance",
  human_confirmed: "HUMAN CONFIRMED · preferred",
  enforced: "ENFORCED · must follow",
};

export default function CapsuleCard({ capsule }: Props) {
  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 8 }}>
        <h2>{capsule.title}</h2>
        <span className={`level-badge level-${capsule.verification_level}`}>
          {LEVEL_LABEL[capsule.verification_level] || capsule.verification_level}
        </span>
      </div>
      <div className="muted small mono">{capsule.capsule_id}</div>
      <div className="divider" />

      <Field label="Triggers">
        {capsule.triggers.map((t) => <span className="tag" key={t}>{t}</span>)}
      </Field>

      <Field label="Strategy">
        <ul className="cap-list">{capsule.strategy.map((s, i) => <li key={i}>{s}</li>)}</ul>
      </Field>
      <Field label="Avoid">
        <ul className="cap-list">{capsule.avoid.map((s, i) => <li key={i}>{s}</li>)}</ul>
      </Field>
      <Field label="Recovery">
        <ul className="cap-list">{capsule.recovery.map((s, i) => <li key={i}>{s}</li>)}</ul>
      </Field>
      <Field label="Safety boundary">
        <ul className="cap-list">
          {capsule.safety.human_confirmation_required.map((s, i) => (
            <li key={i}>⛔ human confirmation required: {s}</li>
          ))}
        </ul>
      </Field>
      <Field label="Evidence (successful path)">
        <div className="mono small">{capsule.evidence.successful_path.join("  →  ")}</div>
      </Field>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="cap-field">
      <div className="lab">{label}</div>
      <div>{children}</div>
    </div>
  );
}
