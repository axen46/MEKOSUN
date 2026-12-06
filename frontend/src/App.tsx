import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import { api, isStaticDemoHost } from "./api/client";
import { SCENARIO_BY_CID, SHOWCASE_SCENARIOS } from "./constants/scenarios";
import { AppSidebar } from "./components/layout/AppSidebar";
import { GuidedTourBanner, TOUR_BEATS } from "./components/layout/GuidedTourBanner";
import { MobileNavDrawer } from "./components/layout/MobileNavDrawer";
import { TopCommandBar, WORKSPACE_TABS } from "./components/layout/TopCommandBar";
import { ExecutiveKpiStrip } from "./components/metrics/ExecutiveKpiStrip";
import { CommandPaletteModal } from "./components/modals/CommandPaletteModal";
import { SarDossierModal } from "./components/modals/SarDossierModal";
import { ShortcutsModal } from "./components/modals/ShortcutsModal";
import { WELCOME_STORAGE_KEY, WelcomeModal } from "./components/modals/WelcomeModal";
import { FloatingToast, type ToastState } from "./components/ui/FloatingToast";
import { FrontierLabView } from "./features/frontier/FrontierLabView";
import { SelfLearningView } from "./features/governance/SelfLearningView";
import { NetworkIntelligenceView } from "./features/intelligence/NetworkIntelligenceView";
import type { CopilotPaneTab, CopilotViewMode } from "./features/replay/CaseCopilotPane";
import { IncidentReplayView } from "./features/replay/IncidentReplayView";
import { MemoryFirewallView } from "./features/sandbox/MemoryFirewallView";
import { useColorScheme } from "./hooks/useColorScheme";
import type {
  AdjudicationRecord,
  AnalystDisposition,
  DecisionRecord,
  EvalReport,
  ReportSource,
  SarBundle,
  StatusResponse,
  StreamPipelineStage,
  StreamStepEvent,
  TraceSpan,
  WorkspaceTabId,
} from "./types/domain";

const SIDEBAR_STORAGE_KEY = "mekosun_sidebar_collapsed";
const SPEED_STORAGE_KEY = "mekosun_replay_speed_ms";
const VIEW_MODE_STORAGE_KEY = "mekosun_view_mode";
const VALID_TABS = new Set<WorkspaceTabId>([
  "replay",
  "intelligence",
  "frontier",
  "sandbox",
  "governance",
]);
const VALID_PANES = new Set<CopilotPaneTab>(["explain", "spans", "sar"]);

function readInitialQueryParams(): {
  tab: WorkspaceTabId;
  cid: string;
  stepIdx: number | null;
  pane: CopilotPaneTab;
  src: ReportSource;
  viewMode: CopilotViewMode;
} {
  if (typeof window === "undefined") {
    return {
      tab: "replay",
      cid: "ATO-A-01",
      stepIdx: null,
      pane: "explain",
      src: "full",
      viewMode: "forensic",
    };
  }
  try {
    const params = new URLSearchParams(window.location.search);
    const rawTab = params.get("tab") as WorkspaceTabId | null;
    const rawCid = params.get("cid");
    const rawStep = params.get("step");
    const rawPane = params.get("pane") as CopilotPaneTab | null;
    const rawSrc = params.get("src") as ReportSource | null;
    const rawView = params.get("view") as CopilotViewMode | null;
    const parsedStep = rawStep ? Number(rawStep) : NaN;
    let storedView: CopilotViewMode = "forensic";
    try {
      const savedView = window.localStorage.getItem(VIEW_MODE_STORAGE_KEY);
      if (savedView === "executive" || savedView === "forensic") {
        storedView = savedView;
      }
    } catch {
      /* ignore storage errors */
    }
    return {
      tab: rawTab && VALID_TABS.has(rawTab) ? rawTab : "replay",
      cid: rawCid || "ATO-A-01",
      stepIdx: Number.isFinite(parsedStep) && parsedStep >= 1 ? parsedStep - 1 : null,
      pane: rawPane && VALID_PANES.has(rawPane) ? rawPane : "explain",
      src: rawSrc === "live" || rawSrc === "full" ? rawSrc : "full",
      viewMode:
        rawView === "executive" || rawView === "forensic" ? rawView : storedView,
    };
  } catch {
    return {
      tab: "replay",
      cid: "ATO-A-01",
      stepIdx: null,
      pane: "explain",
      src: "full",
      viewMode: "forensic",
    };
  }
}

export function App() {
  const initialQuery = useMemo(() => readInitialQueryParams(), []);
  const initialStepRef = useRef<number | null>(initialQuery.stepIdx);
  const preFocusCollapsedRef = useRef<boolean>(false);
  const toastSeqRef = useRef<number>(1);

  const { toggleScheme } = useColorScheme();
  const sarDialogRef = useRef<HTMLDialogElement>(null);
  const cmdDialogRef = useRef<HTMLDialogElement>(null);
  const shortcutsDialogRef = useRef<HTMLDialogElement>(null);
  const drawerDialogRef = useRef<HTMLDialogElement>(null);
  const welcomeDialogRef = useRef<HTMLDialogElement>(null);
  const welcomeAutoOpenedRef = useRef<boolean>(false);
  const hadInitialSearchRef = useRef<boolean>(Boolean(window.location.search));
  const tablistRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  const staticStreamTimersRef = useRef<number[]>([]);
  const panelRefs = useRef<Record<WorkspaceTabId, HTMLDivElement | null>>({
    replay: null,
    intelligence: null,
    frontier: null,
    sandbox: null,
    governance: null,
  });

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true";
    } catch {
      return false;
    }
  });
  const [focusMode, setFocusMode] = useState(false);
  const [viewMode, setViewMode] = useState<CopilotViewMode>(initialQuery.viewMode);
  const [statusInfo, setStatusInfo] = useState<StatusResponse | null>(null);
  const [source, setSource] = useState<ReportSource>(initialQuery.src);
  const [report, setReport] = useState<EvalReport | null>(null);
  const [isLoadingReport, setIsLoadingReport] = useState<boolean>(true);
  const [activeTab, setActiveTab] = useState<WorkspaceTabId>(initialQuery.tab);
  const [activeCid, setActiveCid] = useState<string>(initialQuery.cid);
  const [stepCursor, setStepCursor] = useState<number>(10);
  const [selectedIdx, setSelectedIdx] = useState<number>(initialQuery.stepIdx ?? 0);
  const [copilotTab, setCopilotTab] = useState<CopilotPaneTab>(initialQuery.pane);
  const [tourBeatIdx, setTourBeatIdx] = useState<number | null>(null);
  const [tourTrigger, setTourTrigger] = useState<{ beatId: string; nonce: number } | null>(
    null
  );
  const [autoDemoRunning, setAutoDemoRunning] = useState<boolean>(false);
  const [autoDemoSeconds, setAutoDemoSeconds] = useState<number>(0);
  const [adjudications, setAdjudications] = useState<Record<string, AdjudicationRecord>>({});
  const [isAdjudicating, setIsAdjudicating] = useState<boolean>(false);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [speedMs, setSpeedMs] = useState<number>(() => {
    try {
      const saved = Number(window.localStorage.getItem(SPEED_STORAGE_KEY));
      return [400, 800, 1200].includes(saved) ? saved : 800;
    } catch {
      return 800;
    }
  });
  const [extraPromoted, setExtraPromoted] = useState<number>(0);
  const [toast, setToast] = useState<ToastState | null>(null);
  const [artifactOverrideJson, setArtifactOverrideJson] = useState<string>("");
  const [artifactStatus, setArtifactStatus] = useState<string>("");
  const [isReplayingLive, setIsReplayingLive] = useState<boolean>(false);
  const [isStreaming, setIsStreaming] = useState<boolean>(false);
  const [streamStages, setStreamStages] = useState<StreamPipelineStage[]>([]);
  const [streamMeta, setStreamMeta] = useState<string>("");
  const [isPromoting, setIsPromoting] = useState<boolean>(false);

  const pushToast = useCallback(
    (
      message: string,
      variant: ToastState["variant"] = "success",
      action?: { actionLabel: string; onAction: () => void }
    ) => {
      const id = toastSeqRef.current++;
      setToast(
        message
          ? {
              id,
              message,
              variant,
              ...(action ?? {}),
            }
          : null
      );
    },
    []
  );

  const closeActiveStream = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    for (const tid of staticStreamTimersRef.current) {
      window.clearTimeout(tid);
    }
    staticStreamTimersRef.current = [];
    setIsStreaming(false);
  }, []);

  useEffect(() => () => closeActiveStream(), [closeActiveStream]);

  const applyScenarioSelection = useCallback(
    (data: EvalReport, targetCid: string, preserveStepIdx?: number | null) => {
      closeActiveStream();
      setStreamStages([]);
      setStreamMeta("");
      const walkthroughs = data.meko_collective.trace_walkthroughs;
      const resolvedCid = walkthroughs[targetCid]
        ? targetCid
        : Object.keys(walkthroughs)[0] || "ATO-A-01";
      const decs = walkthroughs[resolvedCid]?.decisions ?? [];
      const firstCritical = decs.findIndex(
        (d) => d.action === "BLOCK" || d.action === "INTERVENE_COERCION"
      );
      setIsPlaying(false);
      setActiveCid(resolvedCid);
      setStepCursor(Math.max(1, decs.length));
      if (
        typeof preserveStepIdx === "number" &&
        preserveStepIdx >= 0 &&
        preserveStepIdx < decs.length
      ) {
        setSelectedIdx(preserveStepIdx);
      } else {
        setSelectedIdx(
          firstCritical >= 0 ? firstCritical : Math.min(3, Math.max(0, decs.length - 1))
        );
      }
      setArtifactOverrideJson("");
      setArtifactStatus("");
    },
    [closeActiveStream]
  );

  useEffect(() => {
    const controller = new AbortController();
    void api
      .getStatus(controller.signal)
      .then((st) => setStatusInfo(st))
      .catch(() => {});
    void api
      .getAdjudications(controller.signal)
      .then((res) => {
        if (res?.items) setAdjudications(res.items);
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoadingReport(true);
    void api
      .getEvalReport(source, controller.signal)
      .then((data) => {
        setReport(data);
        const requestedStep = initialStepRef.current;
        initialStepRef.current = null;
        applyScenarioSelection(data, activeCid, requestedStep);
      })
      .catch((err) => {
        if ((err as Error).name !== "AbortError") {
          pushToast(`Failed to load report: ${(err as Error).message}`, "error");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoadingReport(false);
        }
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source]);

  useEffect(() => {
    if (focusMode) return;
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(sidebarCollapsed));
    } catch {
      /* ignore storage errors */
    }
  }, [sidebarCollapsed, focusMode]);

  useEffect(() => {
    try {
      window.localStorage.setItem(SPEED_STORAGE_KEY, String(speedMs));
    } catch {
      /* ignore storage errors */
    }
  }, [speedMs]);

  useEffect(() => {
    try {
      window.localStorage.setItem(VIEW_MODE_STORAGE_KEY, viewMode);
    } catch {
      /* ignore storage errors */
    }
  }, [viewMode]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const params = new URLSearchParams();
      if (activeTab !== "replay") params.set("tab", activeTab);
      if (activeCid !== "ATO-A-01") params.set("cid", activeCid);
      if (selectedIdx > 0) params.set("step", String(selectedIdx + 1));
      if (copilotTab !== "explain") params.set("pane", copilotTab);
      if (source !== "full") params.set("src", source);
      if (viewMode !== "forensic") params.set("view", viewMode);
      const qs = params.toString();
      const targetUrl = `${window.location.pathname}${qs ? `?${qs}` : ""}${window.location.hash}`;
      window.history.replaceState(null, "", targetUrl);
    } catch {
      /* ignore history errors */
    }
  }, [activeTab, activeCid, selectedIdx, copilotTab, source, viewMode]);

  useEffect(() => {
    const tabMeta = WORKSPACE_TABS.find((t) => t.id === activeTab);
    document.title = `${tabMeta?.titlePrefix ?? "Console"} (${activeCid}) · MEKOSUN Ops`;
  }, [activeTab, activeCid]);

  useEffect(() => {
    if (!isPlaying || !report) return;
    const totalSteps =
      report.meko_collective.trace_walkthroughs[activeCid]?.decisions.length ?? 1;
    const timer = window.setInterval(() => {
      setStepCursor((prev) => {
        if (prev >= totalSteps) {
          setIsPlaying(false);
          return prev;
        }
        const next = prev + 1;
        setSelectedIdx(next - 1);
        return next;
      });
    }, speedMs);
    return () => window.clearInterval(timer);
  }, [isPlaying, report, activeCid, speedMs]);

  useEffect(() => {
    const cleanups: Array<() => void> = [];
    for (const tab of WORKSPACE_TABS) {
      const panelEl = panelRefs.current[tab.id];
      if (!panelEl) continue;
      const onBeforeMatch = () => setActiveTab(tab.id);
      panelEl.addEventListener("beforematch", onBeforeMatch);
      cleanups.push(() => panelEl.removeEventListener("beforematch", onBeforeMatch));
    }

    const scroller = tablistRef.current;
    if (
      scroller &&
      typeof IntersectionObserver !== "undefined" &&
      (typeof CSS === "undefined" || !CSS.supports("animation-timeline", "scroll()"))
    ) {
      const first = scroller.firstElementChild;
      const last = scroller.lastElementChild;
      if (first && last) {
        const obs = new IntersectionObserver(
          (entries) => {
            for (const { target, intersectionRatio } of entries) {
              scroller.classList.toggle(
                target === first ? "more-start" : "more-end",
                intersectionRatio < 1
              );
            }
          },
          { root: scroller, threshold: 1, rootMargin: "1px" }
        );
        obs.observe(first);
        obs.observe(last);
        cleanups.push(() => obs.disconnect());
      }
    }

    return () => cleanups.forEach((fn) => fn());
  }, []);

  const sarBundle: SarBundle | null = useMemo(() => {
    if (!report) return null;
    const baseDec =
      report.baseline_siloed.trace_walkthroughs[activeCid]?.decisions[selectedIdx];
    const mekoDec =
      report.meko_collective.trace_walkthroughs[activeCid]?.decisions[selectedIdx];
    if (!baseDec || !mekoDec) return null;
    return {
      scenario: activeCid,
      account_id: mekoDec.account_id,
      trigger_event_id: mekoDec.event_id,
      campaign_step: mekoDec.campaign_step,
      channel_agent: mekoDec.agent_id,
      baseline_verdict: {
        action: baseDec.action,
        risk_score: baseDec.risk_score,
      },
      meko_verdict: {
        action: mekoDec.action,
        risk_score: mekoDec.risk_score,
        conformal_p_value: mekoDec.conformal_p_value,
        devils_advocate_verdict: mekoDec.devils_advocate_verdict,
        poisoning_detected: mekoDec.poisoning_detected,
        coercion_detected: mekoDec.coercion_detected,
        mandate_violation: mekoDec.mandate_violation,
        consortium_hit: mekoDec.consortium_hit,
        challenge_outcome: mekoDec.challenge_outcome ?? null,
      },
      meko_conversation_id: mekoDec.conversation_id ?? null,
      sar_artifact_hash: mekoDec.artifact_hash ?? null,
      promoted_week1_patterns_active:
        report.meko_collective.promoted_week1_patterns + extraPromoted,
      cited_kb_policies: mekoDec.cited_kb_policies ?? [],
      meko_reasoning: mekoDec.reasoning,
    };
  }, [report, activeCid, selectedIdx, extraPromoted]);

  const displayedSarJson = useMemo(
    () => artifactOverrideJson || (sarBundle ? JSON.stringify(sarBundle, null, 2) : ""),
    [artifactOverrideJson, sarBundle]
  );

  const handleSelectScenario = useCallback(
    (cid: string) => {
      setToast(null);
      setActiveTab("replay");
      if (report) {
        applyScenarioSelection(report, cid);
      } else {
        setActiveCid(cid);
      }
    },
    [report, applyScenarioSelection]
  );

  const handleSelectStepIdx = (idx: number) => {
    setSelectedIdx(idx);
    setArtifactOverrideJson("");
    setArtifactStatus("");
  };

  const nextUnreviewedCid = useMemo(() => {
    if (!report) return null;
    const walkthroughs = report.meko_collective.trace_walkthroughs;
    const candidates = SHOWCASE_SCENARIOS.filter((s) => Boolean(walkthroughs[s.cid]));
    if (candidates.length === 0) return null;
    const curIdx = candidates.findIndex((s) => s.cid === activeCid);
    for (let offset = 1; offset <= candidates.length; offset++) {
      const sc = candidates[(curIdx + offset) % candidates.length];
      if (!sc || sc.cid === activeCid) continue;
      const decs = walkthroughs[sc.cid]?.decisions ?? [];
      const isTriaged = decs.some((d) => {
        const rec = adjudications[`${d.account_id}-${d.event_id}`];
        return rec && rec.disposition !== "open";
      });
      if (!isTriaged) return sc.cid;
    }
    return null;
  }, [report, activeCid, adjudications]);

  const handleAdjudicate = useCallback(
    async (
      decision: DecisionRecord,
      next: AnalystDisposition,
      options?: { silentUndo?: boolean; advanceCid?: string | null }
    ) => {
      if (isAdjudicating) return;
      setIsAdjudicating(true);
      const key = `${decision.account_id}-${decision.event_id}`;
      const previousDisposition: AnalystDisposition =
        adjudications[key]?.disposition ?? "open";
      try {
        const res = await api.adjudicateEvent({
          event_id: decision.event_id,
          account_id: decision.account_id,
          campaign_id: activeCid,
          disposition: next,
          risk_score: decision.risk_score,
          conversation_id: decision.conversation_id ?? undefined,
        });
        setAdjudications((prev) => {
          const updated = { ...prev };
          if (res.record && next !== "open") {
            updated[key] = res.record;
          } else {
            delete updated[key];
          }
          return updated;
        });
        if (options?.advanceCid && report) {
          applyScenarioSelection(report, options.advanceCid);
        }
        const traceTag =
          res.record?.trace_resumed && res.record?.meko_live
            ? " · Trace & Resume synced to Meko Cloud"
            : res.record?.trace_resumed
              ? " · Trace & Resume recorded"
              : "";
        const msg =
          next === "sealed"
            ? `Sealed Event #${decision.event_id} (${decision.account_id}) as CONFIRMED_FRAUD · IPCW p=${res.record?.conformal_p_value ?? decision.conformal_p_value ?? "—"}${traceTag}${options?.advanceCid ? ` · Advanced to ${options.advanceCid}` : ""}`
            : next === "cleared"
              ? `Cleared Event #${decision.event_id} (${decision.account_id}) as benign FALSE_POSITIVE · Conformal weights updated${traceTag}`
              : `Reopened triage for Event #${decision.event_id}`;
        pushToast(
          msg,
          next === "sealed" ? "success" : "info",
          !options?.silentUndo && next !== "open"
            ? {
                actionLabel: "Undo",
                onAction: () => {
                  void handleAdjudicate(decision, previousDisposition, { silentUndo: true });
                },
              }
            : undefined
        );
      } catch (err) {
        pushToast(
          `Adjudication failed: ${err instanceof Error ? err.message : String(err)}`,
          "error"
        );
      } finally {
        setIsAdjudicating(false);
      }
    },
    [activeCid, isAdjudicating, adjudications, pushToast, applyScenarioSelection, report]
  );

  const handleSealAndNext = useCallback(
    (decision: DecisionRecord) => {
      if (!report) return;
      if (nextUnreviewedCid) {
        void handleAdjudicate(decision, "sealed", { advanceCid: nextUnreviewedCid });
      } else {
        void handleAdjudicate(decision, "sealed");
      }
    },
    [report, nextUnreviewedCid, handleAdjudicate]
  );

  const handleToggleFocusMode = useCallback(() => {
    setFocusMode((prev) => {
      if (!prev) {
        preFocusCollapsedRef.current = sidebarCollapsed;
        setSidebarCollapsed(true);
        return true;
      }
      setSidebarCollapsed(preFocusCollapsedRef.current);
      return false;
    });
  }, [sidebarCollapsed]);

  const handleToggleViewMode = useCallback(() => {
    setViewMode((prev) => {
      const next: CopilotViewMode = prev === "forensic" ? "executive" : "forensic";
      pushToast(
        next === "executive"
          ? "Switched to Executive Summary Mode"
          : "Switched to Forensic Analyst Mode",
        "info"
      );
      return next;
    });
  }, [pushToast]);

  const handleCopyPermalink = useCallback(async () => {
    try {
      await navigator.clipboard?.writeText(window.location.href);
      pushToast(`Copied shareable deep link to Step ${selectedIdx + 1} of ${activeCid}.`, "info");
    } catch {
      pushToast("Clipboard copy failed (permission denied).", "error");
    }
  }, [selectedIdx, activeCid, pushToast]);

  const handleSelectTourBeat = useCallback(
    (idx: number) => {
      const beat = TOUR_BEATS[idx];
      if (!beat) return;
      setTourBeatIdx(idx);
      setActiveTab(beat.tab);
      if (beat.cid) {
        if (report) applyScenarioSelection(report, beat.cid);
        else setActiveCid(beat.cid);
      }
    },
    [report, applyScenarioSelection]
  );

  const handleStartAutoDemo = useCallback(() => {
    try {
      window.localStorage?.setItem(WELCOME_STORAGE_KEY, "true");
    } catch {
      // ignore storage errors
    }
    welcomeDialogRef.current?.close?.();
    handleSelectTourBeat(0);
    setAutoDemoSeconds(0);
    setAutoDemoRunning(true);
    setIsPlaying(true);
  }, [handleSelectTourBeat]);

  const handleToggleAutoDemo = useCallback(() => {
    if (autoDemoRunning) {
      setAutoDemoRunning(false);
      return;
    }
    if (autoDemoSeconds >= 60) {
      setAutoDemoSeconds(0);
      handleSelectTourBeat(0);
      setIsPlaying(true);
    }
    setAutoDemoRunning(true);
  }, [autoDemoRunning, autoDemoSeconds, handleSelectTourBeat]);

  useEffect(() => {
    if (import.meta.env.MODE === "test") return;
    if (hadInitialSearchRef.current) return;
    if (!report || welcomeAutoOpenedRef.current) return;
    welcomeAutoOpenedRef.current = true;
    try {
      if (window.localStorage?.getItem(WELCOME_STORAGE_KEY) === "true") return;
    } catch {
      // ignore storage errors
    }
    const dlg = welcomeDialogRef.current;
    if (dlg && !dlg.open) {
      dlg.showModal?.();
    }
  }, [report]);

  useEffect(() => {
    if (!autoDemoRunning) return;
    const id = window.setInterval(() => {
      setAutoDemoSeconds((prev) => (prev < 60 ? prev + 1 : 60));
    }, 1000);
    return () => window.clearInterval(id);
  }, [autoDemoRunning]);

  useEffect(() => {
    if (!autoDemoRunning) return;
    if (autoDemoSeconds === 12) {
      handleSelectTourBeat(1);
      setTourTrigger({ beatId: TOUR_BEATS[1].id, nonce: Date.now() });
    } else if (autoDemoSeconds === 24) {
      handleSelectTourBeat(2);
      setTourTrigger({ beatId: TOUR_BEATS[2].id, nonce: Date.now() });
    } else if (autoDemoSeconds === 36) {
      handleSelectTourBeat(3);
      setTourTrigger({ beatId: TOUR_BEATS[3].id, nonce: Date.now() });
    } else if (autoDemoSeconds === 48) {
      handleSelectTourBeat(4);
      setTourTrigger({ beatId: TOUR_BEATS[4].id, nonce: Date.now() });
    } else if (autoDemoSeconds >= 60) {
      setAutoDemoRunning(false);
      pushToast(
        "60-second Executive Auto-Demo complete. Explore any workspace or restart the tour.",
        "success"
      );
    }
  }, [autoDemoRunning, autoDemoSeconds, handleSelectTourBeat, pushToast]);

  // Global keyboard shortcuts: Cmd/Ctrl+K Palette, ? Shortcuts, J/K step, [/] scenario, 1/2/3 Copilot tabs, S/O adjudication
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        cmdDialogRef.current?.showModal();
        return;
      }

      const target = e.target as HTMLElement | null;
      if (
        target?.closest(
          'input, select, textarea, button, a, summary, dialog, [role="tablist"], [role="toolbar"], [role="region"]'
        ) ||
        document.querySelector("dialog[open]")
      ) {
        return;
      }

      if (e.key === "?") {
        e.preventDefault();
        shortcutsDialogRef.current?.showModal();
        return;
      }

      if (e.key.toLowerCase() === "f") {
        e.preventDefault();
        handleToggleFocusMode();
        return;
      }

      if (e.key.toLowerCase() === "l") {
        e.preventDefault();
        void handleCopyPermalink();
        return;
      }

      if (e.key.toLowerCase() === "e") {
        e.preventDefault();
        handleToggleViewMode();
        return;
      }

      if (e.key === "[" || e.key === "]") {
        const idx = SHOWCASE_SCENARIOS.findIndex((s) => s.cid === activeCid);
        if (idx >= 0) {
          const nextIdx =
            e.key === "]"
              ? (idx + 1) % SHOWCASE_SCENARIOS.length
              : (idx - 1 + SHOWCASE_SCENARIOS.length) % SHOWCASE_SCENARIOS.length;
          handleSelectScenario(SHOWCASE_SCENARIOS[nextIdx]!.cid);
        }
        return;
      }

      if (!report || activeTab !== "replay") return;
      const decs = report.meko_collective.trace_walkthroughs[activeCid]?.decisions ?? [];
      const maxSteps = decs.length || 1;
      const keyLower = e.key.toLowerCase();

      if (e.code === "Space") {
        e.preventDefault();
        setIsPlaying((prev) => {
          if (!prev && stepCursor >= maxSteps) {
            setStepCursor(1);
            setSelectedIdx(0);
          }
          return !prev;
        });
      } else if (e.code === "ArrowRight" || keyLower === "j") {
        setIsPlaying(false);
        setSelectedIdx((prev) => {
          const next = Math.min(maxSteps - 1, prev + 1);
          setStepCursor((sc) => Math.max(sc, next + 1));
          return next;
        });
      } else if (e.code === "ArrowLeft" || keyLower === "k") {
        setIsPlaying(false);
        setSelectedIdx((prev) => Math.max(0, prev - 1));
      } else if (e.key === "1") {
        setCopilotTab("explain");
      } else if (e.key === "2") {
        setCopilotTab("spans");
      } else if (e.key === "3") {
        setCopilotTab("sar");
      } else if (keyLower === "s" || keyLower === "o") {
        const activeDec = decs[selectedIdx];
        if (activeDec) {
          void handleAdjudicate(activeDec, keyLower === "s" ? "sealed" : "cleared");
        }
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [
    report,
    activeTab,
    activeCid,
    stepCursor,
    selectedIdx,
    handleSelectScenario,
    handleAdjudicate,
    handleToggleFocusMode,
    handleToggleViewMode,
    handleCopyPermalink,
  ]);

  const handleTabKeyDown = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (typeof HTMLElement !== "undefined" && "focusGroup" in HTMLElement.prototype) {
      return;
    }
    const buttons = Array.from(
      e.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]')
    );
    const idx = buttons.indexOf(document.activeElement as HTMLButtonElement);
    if (idx < 0) return;
    let nextIdx = -1;
    if (e.key === "ArrowRight") nextIdx = (idx + 1) % buttons.length;
    if (e.key === "ArrowLeft") nextIdx = (idx - 1 + buttons.length) % buttons.length;
    if (e.key === "Home") nextIdx = 0;
    if (e.key === "End") nextIdx = buttons.length - 1;
    if (nextIdx >= 0) {
      e.preventDefault();
      const nextTab = WORKSPACE_TABS[nextIdx];
      if (nextTab) {
        setActiveTab(nextTab.id);
        buttons[nextIdx]?.focus();
        buttons[nextIdx]?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
      }
    }
  };

  const handleReplayLive = async () => {
    setIsReplayingLive(true);
    try {
      const data = await api.replayCampaignLive(activeCid);
      setReport((prev) => {
        if (!prev) return prev;
        const updated: EvalReport = {
          ...prev,
          baseline_siloed: {
            ...prev.baseline_siloed,
            trace_walkthroughs: {
              ...prev.baseline_siloed.trace_walkthroughs,
              [activeCid]: data.baseline_siloed.trace_walkthroughs[activeCid],
            },
          },
          meko_collective: {
            ...prev.meko_collective,
            trace_walkthroughs: {
              ...prev.meko_collective.trace_walkthroughs,
              [activeCid]: data.meko_collective.trace_walkthroughs[activeCid],
            },
          },
        };
        applyScenarioSelection(updated, activeCid);
        return updated;
      });
      pushToast(
        `Live Meko Cloud replay completed for ${activeCid} (live=${String(data.live)}).`,
        "success"
      );
    } catch (err) {
      pushToast(
        `Live replay failed: ${err instanceof Error ? err.message : String(err)}`,
        "error"
      );
    } finally {
      setIsReplayingLive(false);
    }
  };

  const handleStreamCampaign = (overrideCid?: string | unknown) => {
    closeActiveStream();
    const streamCid = typeof overrideCid === "string" ? overrideCid : activeCid;
    setIsPlaying(false);
    setIsStreaming(true);
    setStreamStages([]);
    setStreamMeta(`Connecting ${streamCid}…`);
    setArtifactOverrideJson("");
    setArtifactStatus("");

    if (isStaticDemoHost() && report) {
      const decs = report.meko_collective.trace_walkthroughs[streamCid]?.decisions ?? [];
      const total = decs.length || 1;
      setStreamMeta(`${streamCid} · 0/${total} (Hosted Replay)`);
      decs.forEach((dec, idx) => {
        const tid = window.setTimeout(() => {
          const isAlert = dec.action === "BLOCK" || dec.action === "INTERVENE_COERCION";
          setStreamStages([
            { id: "ingress", label: `Channel (${dec.agent_id})`, status: "ok", detail: `Step ${dec.campaign_step}` },
            { id: "yb", label: "YugabyteDB SQL/Vec", status: "hit", detail: dec.account_id },
            { id: "meko", label: "Meko Shared Memory", status: "hit", detail: "fraud-live-signals + KB" },
            { id: "da", label: "Devil's Advocate", status: isAlert ? "alert" : "ok", detail: dec.devils_advocate_verdict ?? "CLEAR" },
            { id: "gate", label: "Conformal Gate", status: isAlert ? "block" : "ok", detail: `${dec.action} ${dec.risk_score.toFixed(2)}` },
          ]);
          setStreamMeta(`${streamCid} · Step ${idx + 1}/${total} · ${dec.agent_id}`);
          setStepCursor(idx + 1);
          setSelectedIdx(idx);
          if (idx === decs.length - 1) {
            setStreamMeta(`${streamCid} · ${total}/${total} completed`);
            pushToast(`Streamed ${total} multi-agent steps for ${streamCid} (Hosted Static Demo).`, "success");
            setIsStreaming(false);
            staticStreamTimersRef.current = [];
          }
        }, (idx + 1) * 210);
        staticStreamTimersRef.current.push(tid);
      });
      return;
    }

    if (typeof EventSource === "undefined") {
      setIsStreaming(false);
      pushToast("EventSource SSE streaming is unavailable in this browser environment.", "warning");
      return;
    }

    const url = `/api/stream/campaign?cid=${encodeURIComponent(streamCid)}&live=${source === "live" ? "1" : "0"}&delay_ms=220`;
    const es = new EventSource(url);
    eventSourceRef.current = es;

    let startedCleared = false;
    es.addEventListener("start", (evt) => {
      const data = JSON.parse((evt as MessageEvent<string>).data) as {
        campaign_id: string;
        total_steps: number;
        live_meko: boolean;
      };
      setStreamMeta(
        `${data.campaign_id} · 0/${data.total_steps} (${data.live_meko ? "Meko Cloud" : "Hot Plane"})`
      );
      setStepCursor(1);
      setSelectedIdx(0);
    });

    es.addEventListener("step", (evt) => {
      const payload = JSON.parse((evt as MessageEvent<string>).data) as StreamStepEvent;
      setStreamStages(payload.pipeline_stages);
      setStreamMeta(
        `${streamCid} · Step ${payload.step_index + 1}/${payload.total_steps} · ${payload.channel}`
      );
      setReport((prev) => {
        if (!prev) return prev;
        const prevBase = startedCleared
          ? (prev.baseline_siloed.trace_walkthroughs[streamCid]?.decisions ?? [])
          : [];
        const prevMeko = startedCleared
          ? (prev.meko_collective.trace_walkthroughs[streamCid]?.decisions ?? [])
          : [];
        startedCleared = true;
        return {
          ...prev,
          baseline_siloed: {
            ...prev.baseline_siloed,
            trace_walkthroughs: {
              ...prev.baseline_siloed.trace_walkthroughs,
              [streamCid]: {
                ...(prev.baseline_siloed.trace_walkthroughs[streamCid] ?? {}),
                decisions: [...prevBase, payload.baseline_decision],
              },
            },
          },
          meko_collective: {
            ...prev.meko_collective,
            trace_walkthroughs: {
              ...prev.meko_collective.trace_walkthroughs,
              [streamCid]: {
                ...(prev.meko_collective.trace_walkthroughs[streamCid] ?? {}),
                decisions: [...prevMeko, payload.meko_decision],
              },
            },
          },
        };
      });
      setStepCursor(payload.step_index + 1);
      setSelectedIdx(payload.step_index);
    });

    es.addEventListener("complete", (evt) => {
      const done = JSON.parse((evt as MessageEvent<string>).data) as {
        campaign_id: string;
        total_steps: number;
        live_meko: boolean;
        meko_trace?: TraceSpan[];
      };
      setReport((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          meko_collective: {
            ...prev.meko_collective,
            trace_walkthroughs: {
              ...prev.meko_collective.trace_walkthroughs,
              [streamCid]: {
                ...(prev.meko_collective.trace_walkthroughs[streamCid] ?? { decisions: [] }),
                meko_trace: done.meko_trace ?? [],
              },
            },
          },
        };
      });
      setStreamMeta(
        `${done.campaign_id} · ${done.total_steps}/${done.total_steps} completed`
      );
      pushToast(
        `Streamed ${done.total_steps} live agent steps for ${done.campaign_id} (${done.live_meko ? "Meko Cloud" : "Hot Plane"}).`,
        "success"
      );
      closeActiveStream();
    });

    es.onerror = () => {
      closeActiveStream();
      setStreamMeta("Stream ended");
    };
  };

  const handlePromoteTtp = async () => {
    setIsPromoting(true);
    try {
      const res = await api.promoteTtp(activeCid);
      if (res.status === "promoted") {
        setExtraPromoted((p) => p + 1);
        const sr = res.shadow_regression;
        pushToast(
          `Shadow regression passed (${sr?.fp_blocked ?? 0}/${sr?.fp_total ?? 0} travel FP) · AMP=${res.amp_branch?.status ?? "ok"} · memory_promote() stored ${res.promoted_memory_id || "pattern"} in fraud-confirmed-patterns.`,
          "success"
        );
      } else {
        pushToast(`Promotion response: ${JSON.stringify(res)}`, "info");
      }
    } catch (err) {
      pushToast(
        `Promotion failed: ${err instanceof Error ? err.message : String(err)}`,
        "error"
      );
    } finally {
      setIsPromoting(false);
    }
  };

  const handleVerifyLiveArtifact = async () => {
    if (!sarBundle?.sar_artifact_hash) {
      setArtifactStatus("Select a BLOCK step with a SAR artifact hash.");
      return;
    }
    setArtifactStatus("Fetching via artifact_get…");
    try {
      const art = await api.getArtifact(sarBundle.sar_artifact_hash);
      setArtifactOverrideJson(JSON.stringify(art, null, 2));
      setArtifactStatus(`Source: ${art.source || "meko_cloud"}`);
    } catch (err) {
      setArtifactStatus(
        `Error: ${err instanceof Error ? err.message : String(err)}`
      );
    }
  };

  const handleCopySar = async () => {
    if (!displayedSarJson) return;
    try {
      await navigator.clipboard.writeText(displayedSarJson);
      pushToast("Copied SAR evidence JSON to clipboard.", "info");
    } catch {
      pushToast("Clipboard copy failed (permission denied).", "error");
    }
  };

  const handleDownloadSar = () => {
    if (!displayedSarJson || !sarBundle) return;
    const blob = new Blob([displayedSarJson], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `sar_${sarBundle.account_id}_ev${sarBundle.trigger_event_id}.json`;
    a.click();
  };

  const handleToggleNav = useCallback(() => {
    const isDesktop =
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(min-width: 1080px)").matches;
    if (isDesktop) {
      if (drawerDialogRef.current?.open) {
        drawerDialogRef.current.close();
      }
      setDrawerOpen(false);
      setSidebarCollapsed((prev) => !prev);
    } else {
      setDrawerOpen((prev) => !prev);
    }
  }, []);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const mq = window.matchMedia("(min-width: 1080px)");
    const closeDrawerOnDesktop = () => {
      if (mq.matches) {
        if (drawerDialogRef.current?.open) {
          drawerDialogRef.current.close();
        }
        setDrawerOpen(false);
      }
    };
    closeDrawerOnDesktop();
    mq.addEventListener("change", closeDrawerOnDesktop);
    return () => mq.removeEventListener("change", closeDrawerOnDesktop);
  }, []);

  const totalScenarioSteps =
    report?.meko_collective.trace_walkthroughs[activeCid]?.decisions.length ?? 1;
  const activeBaseDecs =
    report?.baseline_siloed.trace_walkthroughs[activeCid]?.decisions ?? [];
  const activeMekoDecs =
    report?.meko_collective.trace_walkthroughs[activeCid]?.decisions ?? [];
  const activeSelectedDec = activeMekoDecs[selectedIdx];

  return (
    <div className="workbench-shell">
      <a href="#console-h1" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <TopCommandBar
        tablistRef={tablistRef}
        activeTab={activeTab}
        source={source}
        report={report}
        statusInfo={statusInfo}
        sidebarCollapsed={sidebarCollapsed}
        drawerOpen={drawerOpen}
        tourActive={tourBeatIdx !== null}
        focusMode={focusMode}
        onToggleNav={handleToggleNav}
        onSelectTab={setActiveTab}
        onTabKeyDown={handleTabKeyDown}
        onChangeSource={(next) => {
          setToast(null);
          setSource(next);
        }}
        onOpenCommandPalette={() => cmdDialogRef.current?.showModal()}
        onOpenSarModal={() => sarDialogRef.current?.showModal()}
        onToggleTour={() => {
          setAutoDemoRunning(false);
          if (tourBeatIdx === null) handleSelectTourBeat(0);
          else setTourBeatIdx(null);
        }}
        onToggleFocusMode={handleToggleFocusMode}
        onOpenShortcuts={() => shortcutsDialogRef.current?.showModal()}
        onToggleTheme={toggleScheme}
      />

      <div className={sidebarCollapsed ? "body-shell sidebar-collapsed" : "body-shell"}>
        <AppSidebar
          collapsed={sidebarCollapsed}
          report={report}
          statusInfo={statusInfo}
          activeCid={activeCid}
          extraPromoted={extraPromoted}
          adjudications={adjudications}
          onSelectScenario={handleSelectScenario}
        />

        <main className="content" id="main-content">
          <h1 className="visually-hidden" id="console-h1" tabIndex={-1}>
            MEKOSUN Fraud Operations and Collective Memory Console
          </h1>

          {tourBeatIdx !== null && (
            <GuidedTourBanner
              beatIdx={tourBeatIdx}
              autoDemoRunning={autoDemoRunning}
              autoDemoSeconds={autoDemoSeconds}
              onToggleAutoDemo={handleToggleAutoDemo}
              onSelectBeat={(idx) => {
                setAutoDemoRunning(false);
                handleSelectTourBeat(idx);
              }}
              onRunBeatAction={(beat) => {
                if (beat.id === "ato") {
                  setActiveTab("replay");
                  handleStreamCampaign();
                } else if (beat.id === "poison") {
                  setActiveTab("sandbox");
                  setTourTrigger({ beatId: "poison", nonce: Date.now() });
                } else if (beat.id === "frontier") {
                  setActiveTab("frontier");
                  setTourTrigger({ beatId: "frontier", nonce: Date.now() });
                } else if (beat.id === "policy") {
                  setActiveTab("intelligence");
                  window.requestAnimationFrame?.(() => {
                    document.getElementById("ringGraphSvg")?.scrollIntoView?.({
                      behavior: "smooth",
                      block: "center",
                    });
                  });
                } else if (beat.id === "governance") {
                  setActiveTab("governance");
                  setTourTrigger({ beatId: "governance", nonce: Date.now() });
                }
              }}
              onClose={() => {
                setAutoDemoRunning(false);
                setTourBeatIdx(null);
              }}
            />
          )}

          {focusMode ? (
            <div className="focus-mode-banner" role="region" aria-label="Focus mode bar">
              <span>Focus Mode Active — KPI summary &amp; incident sidebar hidden</span>
              <button
                type="button"
                className="btn sm primary"
                onClick={handleToggleFocusMode}
              >
                Exit Focus Mode (F)
              </button>
            </div>
          ) : (
            <ExecutiveKpiStrip report={report} isLoading={isLoadingReport} />
          )}

          <div className="tabpanels-host">
            <div
              ref={(el) => {
                panelRefs.current.replay = el;
              }}
              role="tabpanel"
              id="panel-replay"
              aria-labelledby="tab-replay"
              tabIndex={activeTab === "replay" ? 0 : undefined}
              {...(activeTab === "replay"
                ? {}
                : ({ hidden: "until-found" } as Record<string, unknown>))}
            >
              <IncidentReplayView
                report={report}
                isLoading={isLoadingReport}
                viewMode={viewMode}
                onChangeViewMode={setViewMode}
                activeCid={activeCid}
                stepCursor={stepCursor}
                selectedIdx={selectedIdx}
                isPlaying={isPlaying}
                speedMs={speedMs}
                isReplayingLive={isReplayingLive}
                isStreaming={isStreaming}
                streamStages={streamStages}
                streamMeta={streamMeta}
                isPromoting={isPromoting}
                sarBundle={sarBundle}
                displayedSarJson={displayedSarJson}
                artifactStatus={artifactStatus}
                copilotTab={copilotTab}
                onChangeCopilotTab={setCopilotTab}
                adjudications={adjudications}
                isAdjudicating={isAdjudicating}
                onAdjudicate={(dec, next) => void handleAdjudicate(dec, next)}
                onSealAndNext={
                  activeSelectedDec ? () => handleSealAndNext(activeSelectedDec) : undefined
                }
                hasNextUnreviewed={Boolean(nextUnreviewedCid)}
                onCopyPermalink={() => void handleCopyPermalink()}
                onStepPrev={() => {
                  setIsPlaying(false);
                  setStepCursor((prev) => {
                    const next = Math.max(1, prev - 1);
                    handleSelectStepIdx(next - 1);
                    return next;
                  });
                }}
                onTogglePlay={() => {
                  setIsPlaying((prev) => {
                    if (!prev && stepCursor >= totalScenarioSteps) {
                      setStepCursor(1);
                      handleSelectStepIdx(0);
                    }
                    return !prev;
                  });
                }}
                onStepNext={() => {
                  setIsPlaying(false);
                  setStepCursor((prev) => {
                    const next = Math.min(totalScenarioSteps, prev + 1);
                    handleSelectStepIdx(next - 1);
                    return next;
                  });
                }}
                onStepAll={() => {
                  setIsPlaying(false);
                  setStepCursor(totalScenarioSteps);
                }}
                onScrubStep={(step) => {
                  setIsPlaying(false);
                  setStepCursor(step);
                  handleSelectStepIdx(step - 1);
                }}
                onSelectStepIdx={handleSelectStepIdx}
                onChangeSpeed={setSpeedMs}
                onReplayLive={() => void handleReplayLive()}
                onStreamCampaign={handleStreamCampaign}
                onPromoteTtp={() => void handlePromoteTtp()}
                onVerifyLiveArtifact={() => void handleVerifyLiveArtifact()}
                onCopySar={() => void handleCopySar()}
                onDownloadSar={handleDownloadSar}
                onOpenSarModal={() => sarDialogRef.current?.showModal()}
              />
            </div>

            <div
              ref={(el) => {
                panelRefs.current.intelligence = el;
              }}
              role="tabpanel"
              id="panel-ring"
              aria-labelledby="tab-ring"
              tabIndex={activeTab === "intelligence" ? 0 : undefined}
              {...(activeTab === "intelligence"
                ? {}
                : ({ hidden: "until-found" } as Record<string, unknown>))}
            >
              <NetworkIntelligenceView
                report={report}
                onInspectScenario={(cid) => {
                  handleSelectScenario(cid);
                  setActiveTab("replay");
                }}
              />
            </div>

            <div
              ref={(el) => {
                panelRefs.current.frontier = el;
              }}
              role="tabpanel"
              id="panel-v2lab"
              aria-labelledby="tab-v2lab"
              tabIndex={activeTab === "frontier" ? 0 : undefined}
              {...(activeTab === "frontier"
                ? {}
                : ({ hidden: "until-found" } as Record<string, unknown>))}
            >
              <FrontierLabView
                report={report}
                tourRunNonce={tourTrigger?.beatId === "frontier" ? tourTrigger.nonce : 0}
              />
            </div>

            <div
              ref={(el) => {
                panelRefs.current.sandbox = el;
              }}
              role="tabpanel"
              id="panel-sandbox"
              aria-labelledby="tab-sandbox"
              tabIndex={activeTab === "sandbox" ? 0 : undefined}
              {...(activeTab === "sandbox"
                ? {}
                : ({ hidden: "until-found" } as Record<string, unknown>))}
            >
              <MemoryFirewallView
                tourRunNonce={tourTrigger?.beatId === "poison" ? tourTrigger.nonce : 0}
              />
            </div>

            <div
              ref={(el) => {
                panelRefs.current.governance = el;
              }}
              role="tabpanel"
              id="panel-selflearning"
              aria-labelledby="tab-selflearning"
              tabIndex={activeTab === "governance" ? 0 : undefined}
              {...(activeTab === "governance"
                ? {}
                : ({ hidden: "until-found" } as Record<string, unknown>))}
            >
              <SelfLearningView
                isActive={activeTab === "governance"}
                isPromoting={isPromoting}
                tourRunNonce={tourTrigger?.beatId === "governance" ? tourTrigger.nonce : 0}
                onPromoteTtp={() => void handlePromoteTtp()}
                onNotify={(msg) =>
                  pushToast(
                    msg,
                    msg.toLowerCase().includes("fail") || msg.toLowerCase().includes("error")
                      ? "error"
                      : "success"
                  )
                }
              />
            </div>
          </div>
        </main>
      </div>

      <FloatingToast toast={toast} onDismiss={() => setToast(null)} />

      <MobileNavDrawer
        drawerRef={drawerDialogRef}
        isOpen={drawerOpen}
        onOpenChange={setDrawerOpen}
        report={report}
        statusInfo={statusInfo}
        activeCid={activeCid}
        extraPromoted={extraPromoted}
        adjudications={adjudications}
        onSelectScenario={handleSelectScenario}
      />

      <CommandPaletteModal
        dialogRef={cmdDialogRef}
        report={report}
        source={source}
        focusMode={focusMode}
        viewMode={viewMode}
        canUseLiveSource={Boolean(statusInfo?.has_live_report)}
        onSelectScenario={handleSelectScenario}
        onSelectTab={setActiveTab}
        onToggleTheme={toggleScheme}
        onOpenSarModal={() => sarDialogRef.current?.showModal()}
        onStreamCampaign={() => {
          setActiveTab("replay");
          handleStreamCampaign();
        }}
        onReplayLive={() => {
          setActiveTab("replay");
          void handleReplayLive();
        }}
        onPromoteTtp={() => void handlePromoteTtp()}
        onSealCurrent={
          activeSelectedDec
            ? () => void handleAdjudicate(activeSelectedDec, "sealed")
            : undefined
        }
        onStartTour={() => {
          setAutoDemoRunning(false);
          handleSelectTourBeat(0);
        }}
        onStartAutoDemo={handleStartAutoDemo}
        onOpenWelcome={() => {
          cmdDialogRef.current?.close?.();
          welcomeDialogRef.current?.showModal?.();
        }}
        onToggleFocusMode={handleToggleFocusMode}
        onToggleViewMode={handleToggleViewMode}
        onCopyPermalink={() => void handleCopyPermalink()}
        onToggleSource={() => {
          setToast(null);
          setSource((s) => (s === "full" ? "live" : "full"));
        }}
      />

      <SarDossierModal
        dialogRef={sarDialogRef}
        sarBundle={sarBundle}
        displayedSarJson={displayedSarJson}
        artifactStatus={artifactStatus}
        scenarioName={SCENARIO_BY_CID[activeCid]?.name ?? ""}
        baseDecisions={activeBaseDecs}
        allDecisions={activeMekoDecs}
        selectedDecision={activeSelectedDec}
        onVerifyLiveArtifact={() => void handleVerifyLiveArtifact()}
        onCopySar={() => void handleCopySar()}
        onDownloadSar={handleDownloadSar}
      />

      <ShortcutsModal dialogRef={shortcutsDialogRef} />

      <WelcomeModal
        dialogRef={welcomeDialogRef}
        report={report}
        onStartAutoDemo={handleStartAutoDemo}
        onStartGuidedTour={() => {
          setAutoDemoRunning(false);
          handleSelectTourBeat(0);
        }}
      />
    </div>
  );
}
