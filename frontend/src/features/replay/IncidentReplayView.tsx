import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  FastForward,
  Pause,
  Play,
  Sparkles,
  StepBack,
  StepForward,
  Zap,
} from "lucide-react";
import { SCENARIO_BY_CID } from "../../constants/scenarios";
import { useToolbarRovingFallback } from "../../hooks/useFocusGroupFallback";
import type {
  AdjudicationRecord,
  AnalystDisposition,
  DecisionRecord,
  EvalReport,
  SarBundle,
} from "../../types/domain";
import { RiskTrajectoryChart } from "../../components/charts/RiskTrajectoryChart";
import { CaseCopilotPane, type CopilotPaneTab } from "./CaseCopilotPane";
import { KillChainMatrix } from "./KillChainMatrix";

const SPLIT_STORAGE_KEY = "mekosun_copilot_pct";

interface IncidentReplayViewProps {
  report: EvalReport | null;
  activeCid: string;
  stepCursor: number;
  selectedIdx: number;
  isPlaying: boolean;
  speedMs: number;
  isReplayingLive: boolean;
  isPromoting: boolean;
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  copilotTab: CopilotPaneTab;
  onChangeCopilotTab: (tab: CopilotPaneTab) => void;
  adjudications: Record<string, AdjudicationRecord>;
  isAdjudicating: boolean;
  onAdjudicate: (decision: DecisionRecord, next: AnalystDisposition) => void;
  onStepPrev: () => void;
  onTogglePlay: () => void;
  onStepNext: () => void;
  onStepAll: () => void;
  onScrubStep: (step: number) => void;
  onSelectStepIdx: (idx: number) => void;
  onChangeSpeed: (ms: number) => void;
  onReplayLive: () => void;
  onPromoteTtp: () => void;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
  onOpenSarModal: () => void;
}

export function IncidentReplayView({
  report,
  activeCid,
  stepCursor,
  selectedIdx,
  isPlaying,
  speedMs,
  isReplayingLive,
  isPromoting,
  sarBundle,
  displayedSarJson,
  artifactStatus,
  copilotTab,
  onChangeCopilotTab,
  adjudications,
  isAdjudicating,
  onAdjudicate,
  onStepPrev,
  onTogglePlay,
  onStepNext,
  onStepAll,
  onScrubStep,
  onSelectStepIdx,
  onChangeSpeed,
  onReplayLive,
  onPromoteTtp,
  onVerifyLiveArtifact,
  onCopySar,
  onDownloadSar,
  onOpenSarModal,
}: IncidentReplayViewProps) {
  const workbenchRef = useRef<HTMLDivElement>(null);
  const replayToolbarRef = useRef<HTMLDivElement>(null);
  const draggingRef = useRef(false);
  useToolbarRovingFallback(replayToolbarRef);

  const [copilotPct, setCopilotPct] = useState<number>(() => {
    try {
      const saved = Number(window.localStorage.getItem(SPLIT_STORAGE_KEY));
      if (saved >= 32 && saved <= 62) return saved;
    } catch {
      /* ignore storage errors */
    }
    return 42;
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(SPLIT_STORAGE_KEY, String(copilotPct));
    } catch {
      /* ignore storage errors */
    }
  }, [copilotPct]);

  const copilotExpanded = copilotPct >= 52;

  const updatePctFromClientX = (clientX: number) => {
    const el = workbenchRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0) return;
    const rawPct = ((rect.right - clientX) / rect.width) * 100;
    const clamped = Math.round(Math.max(32, Math.min(62, rawPct)));
    setCopilotPct(clamped);
  };

  const handleResizerDown = (e: ReactPointerEvent<HTMLDivElement>) => {
    draggingRef.current = true;
    e.currentTarget.setPointerCapture?.(e.pointerId);
    updatePctFromClientX(e.clientX);
  };

  const handleResizerMove = (e: ReactPointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current) return;
    updatePctFromClientX(e.clientX);
  };

  const handleResizerUp = (e: ReactPointerEvent<HTMLDivElement>) => {
    draggingRef.current = false;
    e.currentTarget.releasePointerCapture?.(e.pointerId);
  };

  const handleResizerKeyDown = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      setCopilotPct((p) => Math.min(62, p + 2));
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      setCopilotPct((p) => Math.max(32, p - 2));
    }
  };

  const meta = SCENARIO_BY_CID[activeCid] ?? {
    title: activeCid,
    subtitle: "",
  };

  const baseWalk = report?.baseline_siloed.trace_walkthroughs[activeCid];
  const mekoWalk = report?.meko_collective.trace_walkthroughs[activeCid];
  const baseDecs = baseWalk?.decisions ?? [];
  const mekoDecs = mekoWalk?.decisions ?? [];
  const traceSpans = mekoWalk?.meko_trace ?? [];

  const convId = mekoDecs.find((d) => d.conversation_id)?.conversation_id || "—";

  return (
    <div
      ref={workbenchRef}
      className={copilotExpanded ? "replay-workbench copilot-expanded" : "replay-workbench"}
      style={{ "--copilot-col": `${copilotPct}%` } as CSSProperties}
    >
      <div className="replay-primary">
        <section className="panel">
          <div className="panel-head">
            <div className="panel-title">
              <h2 id="scenarioHeading">{meta.title}</h2>
              <p id="scenarioSubtitle">{meta.subtitle}</p>
            </div>

            <div
              ref={replayToolbarRef}
              className="replay-toolbar"
              role="toolbar"
              aria-label="Incident replay controls"
              {...({ focusgroup: "toolbar wrap" } as Record<string, unknown>)}
            >
              <div role="group" aria-label="Playback">
                <button
                  type="button"
                  className="btn sm"
                  id="prevBtn"
                  onClick={onStepPrev}
                >
                  <StepBack size={13} aria-hidden="true" />
                  Prev
                </button>
                <button
                  type="button"
                  className="btn sm primary"
                  id="playBtn"
                  onClick={onTogglePlay}
                >
                  {isPlaying ? (
                    <>
                      <Pause size={13} aria-hidden="true" /> Pause
                    </>
                  ) : (
                    <>
                      <Play size={13} aria-hidden="true" /> Play
                    </>
                  )}
                </button>
                <button
                  type="button"
                  className="btn sm"
                  id="nextBtn"
                  onClick={onStepNext}
                >
                  Next
                  <StepForward size={13} aria-hidden="true" />
                </button>
                <button
                  type="button"
                  className="btn sm"
                  id="allBtn"
                  onClick={onStepAll}
                >
                  <FastForward size={13} aria-hidden="true" />
                  Full
                </button>
                <label htmlFor="speedSelect" className="visually-hidden">
                  Replay speed
                </label>
                <select
                  className="speed-select"
                  id="speedSelect"
                  name="replay_speed"
                  value={speedMs}
                  onChange={(e) => onChangeSpeed(Number(e.target.value))}
                >
                  <option value={1200}>0.75x</option>
                  <option value={800}>1.0x</option>
                  <option value={400}>2.0x</option>
                </select>
              </div>

              <span role="separator" aria-orientation="vertical" />

              <div role="group" aria-label="Cloud and TTP promotion">
                <button
                  type="button"
                  className="btn sm live-run"
                  id="runLiveCampaignBtn"
                  aria-disabled={isReplayingLive ? "true" : undefined}
                  onClick={() => {
                    if (!isReplayingLive) onReplayLive();
                  }}
                >
                  <Zap size={13} aria-hidden="true" />
                  {isReplayingLive ? "Running Live…" : "Replay Live"}
                </button>
                <button
                  type="button"
                  className="btn sm promote"
                  id="promoteBtn"
                  aria-disabled={isPromoting ? "true" : undefined}
                  onClick={() => {
                    if (!isPromoting) onPromoteTtp();
                  }}
                >
                  <Sparkles size={13} aria-hidden="true" />
                  {isPromoting ? "Verifying…" : "Promote TTP"}
                </button>
              </div>

              <span className="step-counter" id="stepCounter">
                Step {stepCursor} / {mekoDecs.length || 1} · {convId}
              </span>
            </div>
          </div>

          <div className="scrubber-wrap">
            <label htmlFor="stepScrubber" className="visually-hidden">
              Replay step scrubber
            </label>
            <input
              type="range"
              className="scrubber"
              id="stepScrubber"
              name="step_scrubber"
              min={1}
              max={Math.max(1, mekoDecs.length)}
              value={stepCursor}
              onChange={(e) => onScrubStep(Number(e.target.value))}
            />
          </div>

          <RiskTrajectoryChart
            baseDecisions={baseDecs}
            mekoDecisions={mekoDecs}
            stepCursor={stepCursor}
            selectedIdx={selectedIdx}
            onSelectStep={onSelectStepIdx}
          />
        </section>

        <KillChainMatrix
          baseDecisions={baseDecs}
          mekoDecisions={mekoDecs}
          stepCursor={stepCursor}
          selectedIdx={selectedIdx}
          onSelectStep={onSelectStepIdx}
        />
      </div>

      <div
        className="split-resizer"
        role="separator"
        aria-orientation="vertical"
        tabIndex={0}
        aria-label="Resize forensic copilot pane"
        aria-valuemin={32}
        aria-valuemax={62}
        aria-valuenow={copilotPct}
        title="Drag or use Left/Right arrows to resize Copilot (double-click to reset)"
        onPointerDown={handleResizerDown}
        onPointerMove={handleResizerMove}
        onPointerUp={handleResizerUp}
        onKeyDown={handleResizerKeyDown}
        onDoubleClick={() => setCopilotPct(42)}
      />

      <CaseCopilotPane
        scenarioCid={activeCid}
        baseDecision={baseDecs[selectedIdx]}
        mekoDecision={mekoDecs[selectedIdx]}
        stepIndex={selectedIdx}
        totalSteps={mekoDecs.length}
        allDecisions={mekoDecs}
        traceSpans={traceSpans}
        sarBundle={sarBundle}
        displayedSarJson={displayedSarJson}
        artifactStatus={artifactStatus}
        paneTab={copilotTab}
        onChangePaneTab={onChangeCopilotTab}
        isExpanded={copilotExpanded}
        isReplayingLive={isReplayingLive}
        isAdjudicating={isAdjudicating}
        adjudications={adjudications}
        onAdjudicate={onAdjudicate}
        onToggleExpand={() => setCopilotPct((prev) => (prev >= 52 ? 42 : 58))}
        onSelectStepIdx={onSelectStepIdx}
        onReplayLive={onReplayLive}
        onVerifyLiveArtifact={onVerifyLiveArtifact}
        onCopySar={onCopySar}
        onDownloadSar={onDownloadSar}
        onOpenSarModal={onOpenSarModal}
      />
    </div>
  );
}
