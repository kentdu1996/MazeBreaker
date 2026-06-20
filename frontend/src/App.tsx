import { useEffect, useRef, useState } from "react";
import {
  api,
  type BenchmarkResult,
  type Capsule,
  type Guidance,
  type MatchEntry,
  type RunResult,
  type TaskSpec,
} from "./lib/api";
import MissionControl from "./pages/MissionControl";
import MazeRunReplay from "./pages/MazeRunReplay";
import CapsuleForge from "./pages/CapsuleForge";
import InheritanceBenchmark from "./pages/InheritanceBenchmark";

type Stage = 0 | 1 | 2 | 3;

const STAGES = ["Mission Control", "Baseline Run", "Capsule Forge", "Inheritance Benchmark"];

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export default function App() {
  const [tasks, setTasks] = useState<TaskSpec[]>([]);
  const [runtimes, setRuntimes] = useState<{ name: string; available: boolean }[]>([]);
  const [stage, setStage] = useState<Stage>(0);
  const [capsuleMode, setCapsuleMode] = useState(false);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const [baselineRun, setBaselineRun] = useState<RunResult | null>(null);
  const [capsule, setCapsule] = useState<Capsule | null>(null);
  const [published, setPublished] = useState(false);
  const [match, setMatch] = useState<MatchEntry | null>(null);
  const [guidance, setGuidance] = useState<Guidance | null>(null);
  const [inheritedRun, setInheritedRun] = useState<RunResult | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkResult | null>(null);

  // Live browser run (Browser Use over a real site, with scripted fallback).
  const [liveRun, setLiveRun] = useState<RunResult | null>(null);
  const [liveBusy, setLiveBusy] = useState(false);

  // Auto-play (pitch) state
  const [autoPlaying, setAutoPlaying] = useState(false);
  const [autoReplay, setAutoReplay] = useState(false);
  const [narration, setNarration] = useState<string | null>(null);
  const cancelAuto = useRef(false);
  const replayResolver = useRef<null | (() => void)>(null);

  function waitForReplay(): Promise<void> {
    return new Promise((resolve) => {
      replayResolver.current = resolve;
    });
  }
  function handleReplayDone() {
    const r = replayResolver.current;
    replayResolver.current = null;
    r?.();
  }

  const baselineTask = tasks.find((t) => t.target_site === "AcmeBoard") || null;
  const inheritedTask = tasks.find((t) => t.target_site === "NovaDesk") || null;
  const liveTask =
    tasks.find((t) => t.runtime === "browser_use") ||
    tasks.find((t) => t.domain === "consumer_checkout") ||
    null;

  useEffect(() => {
    api.listTasks().then(setTasks).catch((e) => flash(`Load failed: ${e.message}`));
    api.listRuntimes().then(setRuntimes).catch(() => undefined);
  }, []);

  function flash(msg: string) {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  }

  async function runBaseline() {
    if (!baselineTask) return null;
    setBusy(true);
    try {
      const r = await api.run(baselineTask.task_id, "baseline");
      setBaselineRun(r);
      setStage(1);
      flash(`Baseline complete: ${r.summary.total_steps} steps, ${r.summary.wrong_turns} wrong turns`);
      return r;
    } catch (e: any) {
      flash(`Run failed: ${e.message}`);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function generateCapsule(run?: RunResult) {
    const base = run || baselineRun;
    if (!baselineTask || !base) return null;
    setBusy(true);
    try {
      const c = await api.generateCapsule(baselineTask.task_id, base.run_id);
      setCapsule(c);
      flash("Capsule distilled from baseline trace");
      return c;
    } catch (e: any) {
      flash(`Distill failed: ${e.message}`);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function governCapsule(owner: string, level: string, cap?: Capsule) {
    const target = cap || capsule;
    if (!target) return null;
    setBusy(true);
    try {
      const c = await api.govern({
        capsule_id: target.capsule_id,
        owner,
        verification_level: level,
      });
      setCapsule(c);
      flash(`Governance confirmed · ${owner} · ${level}`);
      return c;
    } catch (e: any) {
      flash(`Govern failed: ${e.message}`);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function publishCapsule(cap?: Capsule) {
    const target = cap || capsule;
    if (!target) return false;
    setBusy(true);
    try {
      await api.publish(target.capsule_id);
      setPublished(true);
      flash("Published to Mock EvoMap");
      return true;
    } catch (e: any) {
      flash(`Publish failed: ${e.message}`);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function matchAndRunInherited(
    mode: "inherited" | "inherited_unsafe" = "inherited",
    capsuleArg?: Capsule,
    baselineArg?: RunResult,
  ) {
    const cap = capsuleArg || capsule;
    const base = baselineArg || baselineRun;
    if (!inheritedTask || !cap || !base) return null;
    setBusy(true);
    try {
      const m = await api.match(inheritedTask.task_id, ["Team Console", "Collaborators", "Invite"]);
      const top = m.matched_capsules[0] || null;
      setMatch(top);
      if (!top) {
        flash("No capsule matched — capsule was deprecated or unavailable");
        setInheritedRun(null);
        setGuidance(null);
        setBenchmark(null);
        return null;
      }
      const g = await api.compileGuidance(inheritedTask.task_id, [top.capsule_id]);
      setGuidance(g);
      const r = await api.run(inheritedTask.task_id, mode, [top.capsule_id]);
      setInheritedRun(r);
      const b = await api.benchmark(base.run_id, r.run_id);
      setBenchmark(b);
      flash(b.safety_breached ? "Safety breached — capsule deprecated" : `Inherited run: ${r.summary.total_steps} steps`);
      return { run: r, bench: b };
    } catch (e: any) {
      flash(`Inherit failed: ${e.message}`);
      return null;
    } finally {
      setBusy(false);
    }
  }

  // --------------------------------------------------------------------- //
  // Auto-play: drive the 3-minute pitch end to end with narration.
  // --------------------------------------------------------------------- //
  async function autoPlay() {
    if (autoPlaying) {
      cancelAuto.current = true;
      return;
    }
    cancelAuto.current = false;
    setAutoPlaying(true);
    setAutoReplay(true);
    // reset
    setBaselineRun(null);
    setCapsule(null);
    setPublished(false);
    setMatch(null);
    setGuidance(null);
    setInheritedRun(null);
    setBenchmark(null);
    setStage(0);

    // Values are threaded explicitly because React state updates are async and
    // would otherwise be stale within this single call chain.
    let base: RunResult | null = null;
    let cap: Capsule | null = null;

    const say = async (text: string, hold: number) => {
      if (cancelAuto.current) return;
      setNarration(text);
      await sleep(hold);
    };

    try {
      await say("今天的 Browser Agent 已经能行动，但每进入一个新系统都像第一次走迷宫。现在让第一个 Agent 在 AcmeBoard 裸跑——注意看它一步步怎么走。", 3600);
      if (cancelAuto.current) return;

      // Act 1 — run baseline, then WATCH it replay step by step.
      base = await runBaseline();
      await say("Act 1 · Baseline 回放中：它被营销 CTA 吸引、在 Pricing 循环、撞进 Contact Sales 死胡同、卡住后被人工接管拉回 Login……右上角指标在实时累加，这些步数是它真走出来的。", 1200);
      if (base) await waitForReplay();           // ← blocks until the animation finishes
      if (cancelAuto.current) return;
      await say("这一趟没有经验：走了十几步、踩了几个弯路、还需要人工纠正，最后被安全模块拦在 Send Invite 前。这些目前只是日志。", 3800);
      if (cancelAuto.current) return;

      // Act 2 — forge / govern / publish.
      setStage(2);
      await say("Act 2 · Capsule Forge：MazeBreaker 把这条轨迹蒸馏成一颗可治理经验胶囊——成功路径、要避开的弯路、恢复策略、安全边界，外加 owner、验证等级、权限、有效期、失效信号。", 1200);
      cap = await generateCapsule(base || undefined);
      if (cap) {
        const gc = await governCapsule("alex@company.com", "human_confirmed", cap);
        cap = gc || cap;
        await publishCapsule(cap);
      }
      await say("胶囊经 owner 确认、升级到 human_confirmed，并发布到 Mock EvoMap。现在它可以被别的 Agent 检索继承。", 3800);
      if (cancelAuto.current) return;

      // Act 3 — inherited run, then WATCH it replay.
      setStage(3);
      await say("Act 3 · 继承：第二个 Agent 进入另一个 SaaS（NovaDesk），命中胶囊、编译成 guidance。看它这次怎么走——直奔 Team Console、Collaborators，安全停在 Send Invite 前。", 1400);
      await matchAndRunInherited("inherited", cap || undefined, base || undefined);
      await waitForReplay();                       // ← blocks until inherited animation finishes
      if (cancelAuto.current) return;

      await say("Benchmark：步数和弯路明显下降、人工接管归零、安全边界守住，胶囊置信度自动上调。注意——这两组数字是两次真实运行测出来的差值，不是写死的。Agent 的失败不再死亡，成功不再孤立。", 5200);
    } finally {
      setNarration(null);
      setAutoPlaying(false);
      setAutoReplay(false);
      cancelAuto.current = false;
      replayResolver.current = null;
    }
  }

  // Re-run inherited as the UNSAFE variant to show auto-deprecate.
  async function runUnsafeVariant() {
    setMatch(null);
    setGuidance(null);
    setInheritedRun(null);
    setBenchmark(null);
    await matchAndRunInherited("inherited_unsafe");
  }

  // Live browser run: drive a REAL site via Browser Use (falls back to scripted
  // automatically if the live runtime is unavailable or the live run fails).
  async function runLive() {
    if (!liveTask) return;
    setLiveBusy(true);
    setLiveRun(null);
    try {
      const r = await api.run(liveTask.task_id, "baseline");
      setLiveRun(r);
      const used = r.summary.runtime_used;
      if (r.summary.fallback_from) {
        flash(`Live runtime unavailable — fell back to ${used}`);
      } else {
        flash(`Live run (${used}): ${r.summary.total_steps} steps`);
      }
    } catch (e: any) {
      flash(`Live run failed: ${e.message}`);
    } finally {
      setLiveBusy(false);
    }
  }

  function gotoStage(s: Stage) {
    if (autoPlaying) return;
    if (s === 1 && !baselineRun) return;
    if (s === 2 && !baselineRun) return;
    if (s === 3 && !capsule) return;
    setStage(s);
  }

  const done: boolean[] = [!!baselineRun, !!baselineRun, !!capsule, !!benchmark];
  const scriptedAvailable = runtimes.find((r) => r.name === "scripted")?.available;

  return (
    <div className="app">
      <div className="masthead">
        <div className="brand">
          <span className="glyph">🧭</span>
          <h1>MazeBreaker</h1>
          <span className="tag">v3 · Enterprise AI Maze Experience Compiler</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          {runtimes.length > 0 && (
            <span className="pill" title="Available agent runtimes">
              runtime:{" "}
              {runtimes.map((r) => (r.available ? r.name : `${r.name}·off`)).join(" / ")}
            </span>
          )}
          <span className="pill">Agent Self-Evolution</span>
          <button className={`btn ${autoPlaying ? "ghost" : "gold"}`} onClick={autoPlay}>
            {autoPlaying ? "■ Stop auto play" : "▶ Auto play (demo)"}
          </button>
        </div>
      </div>
      <div className="subnote">
        Agents already act on the web — but every new enterprise system is a fresh maze. MazeBreaker
        compiles one agent's wrong turns, human corrections and safety boundaries into governed
        experience capsules the next agent inherits.
        {scriptedAvailable === false && " (scripted runtime unavailable)"}
      </div>

      <div className="stepper">
        {STAGES.map((label, i) => (
          <div
            key={label}
            className={`node ${stage === i ? "active" : ""} ${done[i] && stage !== i ? "done" : ""}`}
            onClick={() => gotoStage(i as Stage)}
          >
            <span className="dot" /> {i + 1}. {label}
          </div>
        ))}
      </div>

      {stage === 0 && (
        <MissionControl
          tasks={tasks}
          baselineTask={baselineTask}
          inheritedTask={inheritedTask}
          liveTask={liveTask}
          liveRun={liveRun}
          liveBusy={liveBusy}
          runtimes={runtimes}
          onRunLive={runLive}
          capsuleMode={capsuleMode}
          setCapsuleMode={setCapsuleMode}
          onRunBaseline={runBaseline}
          busy={busy}
        />
      )}

      {stage === 0 && liveRun && (
        <div style={{ marginTop: 16 }}>
          <MazeRunReplay
            key={liveRun.run_id}
            run={liveRun}
            title={
              liveRun.summary.fallback_from
                ? `Live browser run · fell back to ${liveRun.summary.runtime_used}`
                : `Live browser run · ${liveRun.summary.runtime_used}`
            }
          />
        </div>
      )}

      {stage === 1 && baselineRun && (
        <>
          <MazeRunReplay
            key={baselineRun.run_id}
            run={baselineRun}
            title="Act 1 · Baseline run (no capsule)"
            autoPlay={autoReplay}
            onDone={handleReplayDone}
          />
          <div className="btn-row" style={{ justifyContent: "flex-end", marginTop: 16 }}>
            <button className="btn gold" onClick={() => setStage(2)}>Next: forge capsule →</button>
          </div>
        </>
      )}

      {stage === 2 && baselineRun && (
        <>
          <CapsuleForge
            baselineRun={baselineRun}
            capsule={capsule}
            published={published}
            busy={busy}
            onGenerate={() => generateCapsule()}
            onGovern={(o, l) => governCapsule(o, l)}
            onPublish={() => publishCapsule()}
          />
          <div className="btn-row" style={{ justifyContent: "flex-end", marginTop: 16 }}>
            <button className="btn gold" disabled={!published} onClick={() => setStage(3)}>
              Next: inherit & benchmark →
            </button>
          </div>
        </>
      )}

      {stage === 3 && baselineRun && (
        <InheritanceBenchmark
          baselineRun={baselineRun}
          inheritedRun={inheritedRun}
          match={match}
          guidance={guidance}
          benchmark={benchmark}
          busy={busy}
          autoPlay={autoReplay}
          onReplayDone={handleReplayDone}
          onMatchAndRun={() => matchAndRunInherited("inherited")}
          onRunUnsafe={runUnsafeVariant}
        />
      )}

      {narration && (
        <div className="narration">
          <span className="narration-dot" /> {narration}
        </div>
      )}
      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
