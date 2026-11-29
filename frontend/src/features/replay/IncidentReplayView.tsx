import { useRef, useState } from "react";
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
import type { EvalReport, SarBundle } from "../../types/domain";
import { RiskTrajectoryChart } from "../../components/charts/RiskTrajectoryChart";
import { CaseCopilotPane } from "./CaseCopilotPane";
import { KillChainMatrix } from "./KillChainMatrix";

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
  const replayToolbarRef = useRef<HTMLDivElement>(null);
  const [copilotExpanded, setCopilotExpanded] = useState(false);
  useToolbarRovingFallback(replayToolbarRef);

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
      className={copilotExpanded ? "replay-workbench copilot-expanded" : "replay-workbench"}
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

      <CaseCopilotPane
        baseDecision={baseDecs[selectedIdx]}
        mekoDecision={mekoDecs[selectedIdx]}
        stepIndex={selectedIdx}
        totalSteps={mekoDecs.length}
        allDecisions={mekoDecs}
        traceSpans={traceSpans}
        sarBundle={sarBundle}
        displayedSarJson={displayedSarJson}
        artifactStatus={artifactStatus}
        isExpanded={copilotExpanded}
        isReplayingLive={isReplayingLive}
        onToggleExpand={() => setCopilotExpanded((prev) => !prev)}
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
