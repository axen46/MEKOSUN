import { Activity } from "lucide-react";
import type { StreamPipelineStage } from "../../types/domain";

interface AgentWaterfallBarProps {
  stages: StreamPipelineStage[];
  isStreaming: boolean;
  meta: string;
}

const STAGE_TITLES: Record<string, string> = {
  specialist: "Agent Detector",
  yugabytedb: "YugabyteDB SQL",
  meko_memory: "Meko Memory",
  meko_kb: "Meko KB RAG",
  conformal_da: "Conformal + DA",
  verdict: "Final Verdict",
};

function stageChipClass(status: StreamPipelineStage["status"]): string {
  if (status === "block") return "chip red";
  if (status === "alert") return "chip amber";
  if (status === "hit") return "chip violet";
  return "chip green";
}

export function AgentWaterfallBar({
  stages,
  isStreaming,
  meta,
}: AgentWaterfallBarProps) {
  if (stages.length === 0 && !isStreaming) {
    return null;
  }

  return (
    <div
      className="waterfall-box"
      id="agentWaterfallBar"
      role="region"
      aria-label="Live Multi-Agent Pipeline Waterfall"
    >
      <div className="waterfall-head">
        <span
          className="k"
          style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
        >
          <Activity size={13} aria-hidden="true" style={{ color: "var(--accent-bright)" }} />
          Live Multi-Agent Execution Pipeline
        </span>
        <span className="chip blue">
          {isStreaming ? "Streaming SSE…" : meta || "Stream Completed"}
        </span>
      </div>

      <div className="waterfall-grid">
        {stages.map((st, idx) => {
          const title = STAGE_TITLES[st.id] ?? st.label;
          return (
            <div key={st.id} className={`waterfall-card st-${st.status}`}>
              <div className="waterfall-card-top">
                <span className="waterfall-step-title" title={title}>
                  <span style={{ color: "var(--text-muted)", marginInlineEnd: 4 }}>
                    0{idx + 1}
                  </span>
                  {title}
                </span>
                <span className={stageChipClass(st.status)} style={{ fontSize: "0.6rem" }}>
                  {st.status.toUpperCase()}
                </span>
              </div>
              <div className="waterfall-detail" title={st.detail}>
                {st.label !== title ? `${st.label} · ` : ""}
                {st.detail}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
