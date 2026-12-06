import { useCallback, useId, useMemo, useState } from "react";
import { ChevronDown, Database, Search } from "lucide-react";
import {
  SHOWCASE_SCENARIOS,
  type ScenarioCategory,
} from "../../constants/scenarios";
import type {
  AdjudicationRecord,
  AnalystDisposition,
  EvalReport,
  StatusResponse,
} from "../../types/domain";

const CATEGORY_FILTERS: ReadonlyArray<{ id: "all" | ScenarioCategory; label: string }> = [
  { id: "all", label: "All" },
  { id: "ato", label: "ATO" },
  { id: "scam", label: "Scam / Voice" },
  { id: "ai", label: "AI & Poison" },
  { id: "benign", label: "Travel FP" },
];

export interface IncidentQueuePanelProps {
  report: EvalReport | null;
  statusInfo: StatusResponse | null;
  activeCid: string;
  extraPromoted: number;
  adjudications?: Record<string, AdjudicationRecord>;
  onSelectScenario: (cid: string) => void;
}

export function IncidentQueueContent({
  report,
  statusInfo,
  activeCid,
  extraPromoted,
  adjudications = {},
  onSelectScenario,
}: IncidentQueuePanelProps) {
  const searchInputId = useId();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<"all" | ScenarioCategory>("all");
  const [unreviewedOnly, setUnreviewedOnly] = useState(false);

  const getScenarioDisposition = useCallback(
    (cid: string): AnalystDisposition => {
      const decisions = report?.meko_collective.trace_walkthroughs[cid]?.decisions ?? [];
      let hasCleared = false;
      for (const dec of decisions) {
        const rec = adjudications[`${dec.account_id}-${dec.event_id}`];
        if (rec?.disposition === "sealed") return "sealed";
        if (rec?.disposition === "cleared") hasCleared = true;
      }
      return hasCleared ? "cleared" : "open";
    },
    [report, adjudications]
  );

  const triageSummary = useMemo(() => {
    const walkthroughs = report?.meko_collective.trace_walkthroughs;
    const available = SHOWCASE_SCENARIOS.filter((s) =>
      walkthroughs ? Boolean(walkthroughs[s.cid]) : true
    );
    const triaged = available.filter(
      (s) => getScenarioDisposition(s.cid) !== "open"
    ).length;
    const pct = available.length > 0 ? Math.round((triaged / available.length) * 100) : 0;
    return { triaged, total: available.length, pct };
  }, [report, getScenarioDisposition]);

  const visibleScenarios = useMemo(() => {
    const walkthroughs = report?.meko_collective.trace_walkthroughs;
    const q = query.trim().toLowerCase();
    return SHOWCASE_SCENARIOS.filter((s) => {
      const available = walkthroughs ? Boolean(walkthroughs[s.cid]) : true;
      if (!available) return false;
      if (category !== "all" && s.category !== category) return false;
      if (unreviewedOnly && getScenarioDisposition(s.cid) !== "open") return false;
      if (!q) return true;
      const hay = `${s.cid} ${s.name} ${s.accountSummary} ${s.badgeText}`.toLowerCase();
      return hay.includes(q);
    });
  }, [report, query, category, unreviewedOnly, getScenarioDisposition]);

  const datapackStats = useMemo(() => {
    if (!report) {
      return { live: "—", patterns: "—" };
    }
    const counts = report.meko_collective.meko_memory_counts ?? {};
    const keys = Object.keys(counts);
    const liveKey =
      statusInfo && counts[statusInfo.live_datapack_id] !== undefined
        ? statusInfo.live_datapack_id
        : keys[0];
    const patKey =
      statusInfo && counts[statusInfo.patterns_datapack_id] !== undefined
        ? statusInfo.patterns_datapack_id
        : keys[1];
    return {
      live: `${liveKey ? counts[liveKey] : 0} mems`,
      patterns: `${(patKey ? counts[patKey] : 0) + extraPromoted} TTPs`,
    };
  }, [report, statusInfo, extraPromoted]);

  return (
    <>
      <div>
        <div className="nav-section-title">
          Incident Queue (<span>{visibleScenarios.length}</span>)
        </div>

        <div className="sidebar-triage-row" aria-label="Incident triage progress">
          <div className="sidebar-triage-meta">
            <span>
              {triageSummary.triaged}/{triageSummary.total} triaged
            </span>
            <span>{triageSummary.pct}%</span>
          </div>
          <div className="sidebar-progress-bar">
            <div
              className="sidebar-progress-fill"
              style={{ inlineSize: `${triageSummary.pct}%` }}
            />
          </div>
        </div>

        <div className="cat-pills" role="group" aria-label="Filter incidents by category">
          {CATEGORY_FILTERS.map((cat) => (
            <button
              key={cat.id}
              type="button"
              className="cat-pill"
              aria-pressed={category === cat.id}
              onClick={() => setCategory(cat.id)}
            >
              {cat.label}
            </button>
          ))}
          <button
            type="button"
            className="cat-pill"
            aria-pressed={unreviewedOnly}
            onClick={() => setUnreviewedOnly((prev) => !prev)}
          >
            Unreviewed
          </button>
        </div>

        <search className="sidebar-search">
          <label htmlFor={searchInputId} className="visually-hidden">
            Filter showcase scenarios
          </label>
          <Search size={14} className="sidebar-search-icon" aria-hidden="true" />
          <input
            id={searchInputId}
            name="scenario_filter"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter ID, account, TTP…"
            autoComplete="off"
            autoCorrect="off"
            autoCapitalize="none"
            spellCheck={false}
          />
        </search>
      </div>

      <div className="scenario-scroll">
        {visibleScenarios.map((sc) => {
          const isActive = sc.cid === activeCid;
          const badgeCls =
            sc.badgeVariant === "emerald" ? "sc-badge" : `sc-badge ${sc.badgeVariant}`;
          const scDisposition = getScenarioDisposition(sc.cid);
          return (
            <button
              key={sc.cid}
              type="button"
              className={`scenario-item${isActive ? " active" : ""}`}
              data-cid={sc.cid}
              onClick={() => onSelectScenario(sc.cid)}
            >
              <div className="sc-top">
                <span className="sc-id">{sc.cid}</span>
                <div style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                  {scDisposition === "sealed" && (
                    <span className="sc-triage-pill sealed">✓ Sealed</span>
                  )}
                  {scDisposition === "cleared" && (
                    <span className="sc-triage-pill cleared">○ Cleared</span>
                  )}
                  <span className={badgeCls}>{sc.badgeText}</span>
                </div>
              </div>
              <div className="sc-name">{sc.name}</div>
              <div className="sc-sub">{sc.accountSummary}</div>
            </button>
          );
        })}
      </div>

      <div className="sidebar-provenance-bar" aria-label="Active backend planes">
        <span className="prov-pill">
          <span
            className={`prov-dot ${statusInfo?.meko_live_configured ? "live" : "local"}`}
            aria-hidden="true"
          />
          {statusInfo?.meko_live_configured ? "Meko Cloud" : "Local Hot Plane"}
        </span>
        <span className="prov-pill">
          <span
            className={`prov-dot ${
              statusInfo?.yb_mode === "yugabytedb_ysql_live" ? "live" : "muted"
            }`}
            aria-hidden="true"
          />
          {statusInfo?.yb_mode === "yugabytedb_ysql_live"
            ? "YugabyteDB YSQL"
            : "JSONL Snapshot"}
        </span>
      </div>

      <details className="sidebar-infra">
        <summary>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
            <Database size={12} aria-hidden="true" />
            Meko Datapacks &amp; Storage
          </span>
          <ChevronDown size={13} aria-hidden="true" />
        </summary>
        <div style={{ marginBlockStart: "0.45rem" }}>
          <div className="dp-row">
            <span className="dp-name">fraud-live-signals</span>
            <span className="dp-count">{datapackStats.live}</span>
          </div>
          <div className="dp-row">
            <span className="dp-name">fraud-confirmed-patterns</span>
            <span className="dp-count">{datapackStats.patterns}</span>
          </div>
          <div className="dp-row">
            <span className="dp-name">fraud-consortium-shared</span>
            <span className="dp-count">HMAC Zero-PII</span>
          </div>
          <div className="dp-row">
            <span className="dp-name">YugabyteDB raw_events</span>
            <span className="dp-count">
              {statusInfo?.yb_mode === "yugabytedb_ysql_live"
                ? "YSQL Live · pgvector"
                : "Local JSONL · 2,600"}
            </span>
          </div>
          <div className="dp-row">
            <span className="dp-name">MEKOSUN MCP Server</span>
            <span className="dp-count">5 tools · stdio/HTTP</span>
          </div>
        </div>
      </details>
    </>
  );
}

export function AppSidebar({
  collapsed = false,
  ...props
}: IncidentQueuePanelProps & { collapsed?: boolean }) {
  return (
    <aside
      id="desktop-incident-sidebar"
      className="sidebar"
      aria-label="Incident Queue and Governed Datapacks"
      hidden={collapsed}
    >
      <IncidentQueueContent {...props} />
    </aside>
  );
}
