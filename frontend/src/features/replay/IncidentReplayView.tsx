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
  Radio,
  SkipForward,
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
  StreamPipelineStage,
} from "../../types/domain";
import { computeMemoryAdvantage } from "../../utils/parseDecision";
import { RiskTrajectoryChart } from "../../components/charts/RiskTrajectoryChart";
import { AgentWaterfallBar } from "./AgentWaterfallBar";
import {
  CaseCopilotPane,
  type CopilotPaneTab,
  type CopilotViewMode,
} from "./CaseCopilotPane";
import { KillChainMatrix } from "./KillChainMatrix";

const SPLIT_STORAGE_KEY = "mekosun_copilot_pct";

interface IncidentReplayViewProps {
  report: EvalReport | null;
  isLoading?: boolean;
  viewMode?: CopilotViewMode;
  onChangeViewMode?: (mode: CopilotViewMode) => void;
  activeCid: string;
  stepCursor: number;
  selectedIdx: number;
  isPlaying: boolean;
  speedMs: number;
  isReplayingLive: boolean;
  isStreaming: boolean;
  streamStages: StreamPipelineStage[];
  streamMeta: string;
  isPromoting: boolean;
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  copilotTab: CopilotPaneTab;
  onChangeCopilotTab: (tab: CopilotPaneTab) => void;
  adjudications: Record<string, AdjudicationRecord>;
  isAdjudicating: boolean;
  onAdjudicate: (decision: DecisionRecord, next: AnalystDisposition) => void;
  onSealAndNext?: () => void;
  hasNextUnreviewed?: boolean;
  onCopyPermalink?: () => void;
  onStepPrev: () => void;
  onTogglePlay: () => void;
  onStepNext: () => void;
  onStepAll: () => void;
  onScrubStep: (step: number) => void;
  onSelectStepIdx: (idx: number) => void;
  onChangeSpeed: (ms: number) => void;
  onReplayLive: () => void;
  onStreamCampaign: () => void;
  onPromoteTtp: () => void;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
  onOpenSarModal: () => void;
}

export function IncidentReplayView({
  report,
  isLoading = false,
  viewMode = "forensic",
  onChangeViewMode,
  activeCid,
  stepCursor,
  selectedIdx,
  isPlaying,
  speedMs,
  isReplayingLive,
  isStreaming,
  streamStages,
  streamMeta,
  isPromoting,
  sarBundle,
  displayedSarJson,
  artifactStatus,
  copilotTab,
  onChangeCopilotTab,
  adjudications,
  isAdjudicating,
  onAdjudicate,
  onSealAndNext,
  hasNextUnreviewed,
  onCopyPermalink,
  onStepPrev,
  onTogglePlay,
  onStepNext,
  onStepAll,
  onScrubStep,
  onSelectStepIdx,
  onChangeSpeed,
  onReplayLive,
  onStreamCampaign,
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

  const handleJumpNextCatch = () => {
    if (mekoDecs.length === 0) return;
    for (let offset = 1; offset <= mekoDecs.length; offset++) {
      const idx = (selectedIdx + offset) % mekoDecs.length;
      const md = mekoDecs[idx]!;
      const bd = baseDecs[idx];
      if (computeMemoryAdvantage(bd, md).label !== null || md.action !== "ALLOW") {
        onScrubStep(Math.max(stepCursor, idx + 1));
        onSelectStepIdx(idx);
        return;
      }
    }
  };

  if (isLoading && !report) {
    return (
      <div
        ref={workbenchRef}
        className="replay-workbench"
        style={{ "--copilot-col": `${copilotPct}%` } as CSSProperties}
      >
        <div className="replay-primary">
          <section className="panel">
            <div className="skeleton-pulse" style={{ blockSize: 290, inlineSize: "100%" }} />
          </section>
          <section className="panel">
            <div className="skeleton-pulse" style={{ blockSize: 220, inlineSize: "100%" }} />
          </section>
        </div>
        <div className="split-resizer" aria-hidden="true" />
        <section className="panel copilot-sticky">
          <div className="skeleton-pulse" style={{ blockSize: 480, inlineSize: "100%" }} />
        </section>
      </div>
    );
  }

  return (
    <div
      ref={workbenchRef}
      className={`${copilotExpanded ? "replay-workbench copilot-expanded" : "replay-workbench"}${
        isLoading ? " is-reloading" : ""
      }`}
      style={{ "--copilot-col": `${copilotPct}%` } as CSSProperties}
    >
      <div className="replay-primary">
        <section className="panel">
          <div className="panel-head replay-panel-head">
            <div className="panel-title">
              <h2
                id="scenarioHeading"
                className="replay-title-singleline"
                title={meta.title}
              >
                {meta.title}
              </h2>
              <p id="scenarioSubtitle">{meta.subtitle}</p>
            </div>

            <div style={{ display: "inline-flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
              {isLoading && <span className="chip amber">Updating telemetry…</span>}
              <span
                className="chip blue mono"
                id="stepCounter"
                title={`Trace: ${convId}`}
                style={{ flexShrink: 0 }}
              >
                Step {stepCursor} / {mekoDecs.length || 1}
              </span>
            </div>
          </div>

          <div
            ref={replayToolbarRef}
            className="replay-action-deck"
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
              <button
                type="button"
                className="btn sm"
                id="jumpDivergenceBtn"
                title="Jump to next Meko win or escalation"
                onClick={handleJumpNextCatch}
              >
                <SkipForward size={13} aria-hidden="true" />
                Next Catch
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

            <div role="group" aria-label="Cloud and TTP promotion">
              <button
                type="button"
                className="btn sm"
                id="streamLiveCampaignBtn"
                aria-disabled={isStreaming ? "true" : undefined}
                onClick={() => {
                  if (!isStreaming) onStreamCampaign();
                }}
              >
                <Radio size={13} aria-hidden="true" />
                {isStreaming ? "Streaming…" : "Stream Agents"}
              </button>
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
              style={
                {
                  "--scrubber-pct": `${
                    mekoDecs.length > 1
                      ? ((stepCursor - 1) / (mekoDecs.length - 1)) * 100
                      : 100
                  }%`,
                } as CSSProperties
              }
              onChange={(e) => onScrubStep(Number(e.target.value))}
            />
          </div>

          <AgentWaterfallBar
            stages={streamStages}
            isStreaming={isStreaming}
            meta={streamMeta}
          />

          <RiskTrajectoryChart
            baseDecisions={baseDecs}
            mekoDecisions={mekoDecs}
            stepCursor={stepCursor}
            selectedIdx={selectedIdx}
            onSelectStep={onSelectStepIdx}
          />
        </section>

        <KillChainMatrix
          scenarioCid={activeCid}
          baseDecisions={baseDecs}
          mekoDecisions={mekoDecs}
          adjudications={adjudications}
          viewMode={viewMode}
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
        viewMode={viewMode}
        onChangeViewMode={onChangeViewMode}
        isExpanded={copilotExpanded}
        isReplayingLive={isReplayingLive}
        isAdjudicating={isAdjudicating}
        adjudications={adjudications}
        onAdjudicate={onAdjudicate}
        onSealAndNext={onSealAndNext}
        hasNextUnreviewed={hasNextUnreviewed}
        onCopyPermalink={onCopyPermalink}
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
