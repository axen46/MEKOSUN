import { useCallback, useEffect, useId, useRef, useState } from "react";
import { RefreshCw, Sparkles, TrendingUp } from "lucide-react";
import { api } from "../../api/client";
import { useToolbarRovingFallback } from "../../hooks/useFocusGroupFallback";
import type { SelfLearningDashboard } from "../../types/domain";
import { VerdictBadge } from "../../components/ui/VerdictBadge";

interface SelfLearningViewProps {
  isActive: boolean;
  isPromoting: boolean;
  tourRunNonce?: number;
  onPromoteTtp: () => void;
  onNotify: (msg: string) => void;
}

export function SelfLearningView({
  isActive,
  isPromoting,
  tourRunNonce = 0,
  onPromoteTtp,
  onNotify,
}: SelfLearningViewProps) {
  const captionId = useId();
  const toolbarRef = useRef<HTMLDivElement>(null);
  const lastTourNonceRef = useRef<number>(0);
  useToolbarRovingFallback(toolbarRef);

  const [dashboard, setDashboard] = useState<SelfLearningDashboard | null>(null);
  const [statusMeta, setStatusMeta] = useState(
    "Click Refresh or switch tab to query Meko Cloud"
  );
  const [loading, setLoading] = useState(false);
  const [boosting, setBoosting] = useState(false);
  const [fixingId, setFixingId] = useState<string | null>(null);
  const loadedOnceRef = useRef(false);

  const fetchTelemetry = useCallback(async (refresh: boolean) => {
    setLoading(true);
    setStatusMeta("Querying Meko Cloud…");
    try {
      const data = await api.getSelfLearning(refresh);
      setDashboard(data);
      const rows = data.query_log?.rows ?? [];
      const docs = data.knowledge_documents ?? [];
      setStatusMeta(
        `Mode: ${data.mode} · ${rows.length} recent query logs · ${docs.length} KB docs`
      );
    } catch (err) {
      setStatusMeta(`Error: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isActive && !loadedOnceRef.current) {
      loadedOnceRef.current = true;
      void fetchTelemetry(false);
    }
  }, [isActive, fetchTelemetry]);

  useEffect(() => {
    if (!tourRunNonce || tourRunNonce === lastTourNonceRef.current) return;
    lastTourNonceRef.current = tourRunNonce;
    loadedOnceRef.current = true;
    void fetchTelemetry(true);
  }, [tourRunNonce, fetchTelemetry]);

  const handleBoost = async () => {
    if (boosting) return;
    setBoosting(true);
    try {
      const res = await api.boostSelfLearning(4);
      onNotify(
        `Self-Learning boost completed: ${res.calibration_searches} calibration searches, ${res.remediated_count} shortfalls verified.`
      );
      await fetchTelemetry(true);
    } catch (err) {
      onNotify(`Boost failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setBoosting(false);
    }
  };

  const handleFixRow = async (logId: string, query: string) => {
    if (fixingId) return;
    setFixingId(logId);
    try {
      const res = await api.verifySelfLearningGap(logId, query);
      onNotify(
        `Self-learning verify completed: ${JSON.stringify(res.verify_result ?? res)}`
      );
      await fetchTelemetry(true);
    } catch (err) {
      onNotify(`Verify failed: ${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setFixingId(null);
    }
  };

  const q = dashboard?.selflearning_status?.quality;
  const br = dashboard?.selflearning_status?.breakdown?.totals;
  const bud = dashboard?.amp_core_budget;
  const docs = dashboard?.knowledge_documents ?? [];
  const rows = dashboard?.query_log?.rows ?? [];

  const summaryItems = dashboard
    ? [
        [
          "Search Quality",
          `${q?.pct ?? "—"}% (potential ${q?.potential_pct ?? 100}%)`,
        ],
        [
          "Logged Searches",
          `${q?.searches ?? 0} (avg score ${br?.avg_score ?? "—"})`,
        ],
        [
          "AMP Core Budget",
          `${bud?.used_cores ?? 0} / ${bud?.max_cores ?? 0.5} vCPU (${bud?.tier || "free"})`,
        ],
        [
          "AMP Clusters / KB Docs",
          `${(dashboard.amp_clusters ?? []).length} clusters · ${docs.length} KB docs`,
        ],
      ]
    : [];

  return (
    <div className="panel-inner">
      <section className="panel">
        <div className="panel-head">
          <div className="panel-title">
            <h2>Meko Self-Learning Quality, Query Telemetry &amp; AMP Governance</h2>
            <p>
              Monitor retrieval quality bands, YugabyteDB AMP core budgets, knowledge base
              playbooks, and close recall gaps live.
            </p>
          </div>

          <div
            ref={toolbarRef}
            role="toolbar"
            aria-label="Self-learning controls"
            {...({ focusgroup: "toolbar wrap" } as Record<string, unknown>)}
          >
            <div role="group" aria-label="Self-learning actions">
              <button
                type="button"
                className="btn primary"
                id="refreshSlBtn"
                aria-disabled={loading ? "true" : undefined}
                onClick={() => {
                  if (!loading) void fetchTelemetry(true);
                }}
              >
                <RefreshCw size={13} aria-hidden="true" />
                {loading ? "Refreshing…" : "Refresh Live Telemetry"}
              </button>
              <button
                type="button"
                className="btn live-run"
                id="boostSlBtn"
                aria-disabled={boosting ? "true" : undefined}
                onClick={() => void handleBoost()}
              >
                <TrendingUp size={13} aria-hidden="true" />
                {boosting ? "Boosting Quality…" : "Boost Self-Learning Quality"}
              </button>
              <button
                type="button"
                className="btn promote"
                id="promoteSlBtn"
                aria-disabled={isPromoting ? "true" : undefined}
                onClick={() => {
                  if (!isPromoting) onPromoteTtp();
                }}
              >
                <Sparkles size={13} aria-hidden="true" />
                {isPromoting ? "Shadow-Verifying…" : "Shadow-Verify & Promote TTP"}
              </button>
            </div>
            <span className="step-counter" id="slStatusMeta">
              {statusMeta}
            </span>
          </div>
        </div>

        <div
          className="summary-grid"
          id="slSummaryGrid"
          style={{ marginBlockEnd: 12 }}
        >
          {summaryItems.map(([k, v]) => (
            <div key={k} className="kv-box">
              <div className="k">{k}</div>
              <div className="v">{v}</div>
            </div>
          ))}
        </div>

        {docs.length > 0 && (
          <div className="ev-chips" id="slDocsWrap" style={{ marginBlockEnd: 12 }}>
            {docs.slice(0, 8).map((doc, idx) => (
              <span key={doc.id ?? idx} className="chip blue" title={doc.id || ""}>
                KB #{idx + 1} · {doc.title || `${(doc.id || "playbook").slice(0, 12)}…`}
              </span>
            ))}
          </div>
        )}

        <div id="slTablesWrap">
          {rows.length === 0 ? (
            <div className="narrative-box">
              No query log entries recorded yet. Trigger a live replay to populate Meko
              Self-Learning telemetry.
            </div>
          ) : (
            <div
              tabIndex={0}
              role="region"
              aria-labelledby={captionId}
              className="table-wrapper"
            >
              <table className="data-table">
                <caption id={captionId}>
                  Recent Meko Cloud context_search Telemetry ({dashboard?.datapack_id || ""})
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Band</th>
                    <th scope="col">Score</th>
                    <th scope="col">Query</th>
                    <th scope="col">Reason</th>
                    <th scope="col">Remediation</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.slice(0, 6).map((r) => (
                    <tr key={r.id}>
                      <td data-col="Band">
                        <VerdictBadge
                          action={
                            r.band === "high"
                              ? "ALLOW"
                              : r.band === "mid"
                                ? "STEP_UP"
                                : "BLOCK"
                          }
                          customLabel={r.band}
                        />
                      </td>
                      <td data-col="Score" className="mono">
                        {typeof r.best_score === "number"
                          ? r.best_score.toFixed(4)
                          : r.best_score}
                      </td>
                      <td
                        data-col="Query"
                        className="mono"
                        style={{
                          fontSize: 11.5,
                          whiteSpace: "normal",
                          overflowWrap: "anywhere",
                          minInlineSize: "14rem",
                        }}
                      >
                        {r.query}
                      </td>
                      <td data-col="Reason">{r.reason || (r.band === "high" ? "exact_match" : r.note || "")}</td>
                      <td data-col="Remediation" style={{ whiteSpace: "nowrap" }}>
                        {r.band === "high" ? (
                          <span className="chip green">Optimal</span>
                        ) : (
                          <button
                            type="button"
                            className="btn sm sl-fix-btn"
                            aria-disabled={fixingId === r.id ? "true" : undefined}
                            onClick={() => void handleFixRow(r.id, r.query)}
                          >
                            {fixingId === r.id ? "Verifying…" : "Fix & Verify"}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
