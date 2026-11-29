import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import { api } from "./api/client";
import { SHOWCASE_SCENARIOS } from "./constants/scenarios";
import { AppSidebar } from "./components/layout/AppSidebar";
import { GuidedTourBanner, TOUR_BEATS } from "./components/layout/GuidedTourBanner";
import { MobileNavDrawer } from "./components/layout/MobileNavDrawer";
import { TopCommandBar, WORKSPACE_TABS } from "./components/layout/TopCommandBar";
import { ExecutiveKpiStrip } from "./components/metrics/ExecutiveKpiStrip";
import { CommandPaletteModal } from "./components/modals/CommandPaletteModal";
import { SarDossierModal } from "./components/modals/SarDossierModal";
import { ShortcutsModal } from "./components/modals/ShortcutsModal";
import { FrontierLabView } from "./features/frontier/FrontierLabView";
import { SelfLearningView } from "./features/governance/SelfLearningView";
import { NetworkIntelligenceView } from "./features/intelligence/NetworkIntelligenceView";
import type { CopilotPaneTab } from "./features/replay/CaseCopilotPane";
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
  WorkspaceTabId,
} from "./types/domain";

export function App() {
  const { toggleScheme } = useColorScheme();
  const sarDialogRef = useRef<HTMLDialogElement>(null);
  const cmdDialogRef = useRef<HTMLDialogElement>(null);
  const shortcutsDialogRef = useRef<HTMLDialogElement>(null);
  const drawerDialogRef = useRef<HTMLDialogElement>(null);
  const tablistRef = useRef<HTMLDivElement>(null);
  const panelRefs = useRef<Record<WorkspaceTabId, HTMLDivElement | null>>({
    replay: null,
    intelligence: null,
    frontier: null,
    sandbox: null,
    governance: null,
  });

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [statusInfo, setStatusInfo] = useState<StatusResponse | null>(null);
  const [source, setSource] = useState<ReportSource>("full");
  const [report, setReport] = useState<EvalReport | null>(null);
  const [activeTab, setActiveTab] = useState<WorkspaceTabId>("replay");
  const [activeCid, setActiveCid] = useState<string>("ATO-A-01");
  const [stepCursor, setStepCursor] = useState<number>(10);
  const [selectedIdx, setSelectedIdx] = useState<number>(0);
  const [copilotTab, setCopilotTab] = useState<CopilotPaneTab>("explain");
  const [tourBeatIdx, setTourBeatIdx] = useState<number | null>(null);
  const [adjudications, setAdjudications] = useState<Record<string, AdjudicationRecord>>({});
  const [isAdjudicating, setIsAdjudicating] = useState<boolean>(false);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [speedMs, setSpeedMs] = useState<number>(800);
  const [extraPromoted, setExtraPromoted] = useState<number>(0);
  const [toastMessage, setToastMessage] = useState<string>("");
  const [artifactOverrideJson, setArtifactOverrideJson] = useState<string>("");
  const [artifactStatus, setArtifactStatus] = useState<string>("");
  const [isReplayingLive, setIsReplayingLive] = useState<boolean>(false);
  const [isPromoting, setIsPromoting] = useState<boolean>(false);

  const applyScenarioSelection = useCallback((data: EvalReport, targetCid: string) => {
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
    setSelectedIdx(
      firstCritical >= 0 ? firstCritical : Math.min(3, Math.max(0, decs.length - 1))
    );
    setArtifactOverrideJson("");
    setArtifactStatus("");
  }, []);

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
    void api
      .getEvalReport(source, controller.signal)
      .then((data) => {
        setReport(data);
        applyScenarioSelection(data, activeCid);
      })
      .catch((err) => {
        if ((err as Error).name !== "AbortError") {
          setToastMessage(`Failed to load report: ${(err as Error).message}`);
        }
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source]);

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
      meko_reasoning: mekoDec.reasoning,
    };
  }, [report, activeCid, selectedIdx, extraPromoted]);

  const displayedSarJson = useMemo(
    () => artifactOverrideJson || (sarBundle ? JSON.stringify(sarBundle, null, 2) : ""),
    [artifactOverrideJson, sarBundle]
  );

  const handleSelectScenario = useCallback(
    (cid: string) => {
      setToastMessage("");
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

  const handleAdjudicate = useCallback(
    async (decision: DecisionRecord, next: AnalystDisposition) => {
      if (isAdjudicating) return;
      setIsAdjudicating(true);
      const key = `${decision.account_id}-${decision.event_id}`;
      try {
        const res = await api.adjudicateEvent({
          event_id: decision.event_id,
          account_id: decision.account_id,
          campaign_id: activeCid,
          disposition: next,
          risk_score: decision.risk_score,
        });
        setAdjudications((prev) => {
          const updated = { ...prev };
          if (res.record) {
            updated[key] = res.record;
          } else {
            delete updated[key];
          }
          return updated;
        });
        setToastMessage(
          next === "sealed"
            ? `Sealed Event #${decision.event_id} (${decision.account_id}) as CONFIRMED_FRAUD · IPCW p=${res.record?.conformal_p_value ?? decision.conformal_p_value ?? "—"}`
            : next === "cleared"
              ? `Cleared Event #${decision.event_id} (${decision.account_id}) as benign FALSE_POSITIVE · Conformal weights updated`
              : `Reopened triage for Event #${decision.event_id}`
        );
      } catch (err) {
        setToastMessage(
          `Adjudication failed: ${err instanceof Error ? err.message : String(err)}`
        );
      } finally {
        setIsAdjudicating(false);
      }
    },
    [activeCid, isAdjudicating]
  );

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
      setToastMessage(
        `Live Meko Cloud replay completed for ${activeCid} (live=${String(data.live)}).`
      );
    } catch (err) {
      setToastMessage(
        `Live replay failed: ${err instanceof Error ? err.message : String(err)}`
      );
    } finally {
      setIsReplayingLive(false);
    }
  };

  const handlePromoteTtp = async () => {
    setIsPromoting(true);
    try {
      const res = await api.promoteTtp(activeCid);
      if (res.status === "promoted") {
        setExtraPromoted((p) => p + 1);
        const sr = res.shadow_regression;
        setToastMessage(
          `Shadow regression passed (${sr?.fp_blocked ?? 0}/${sr?.fp_total ?? 0} travel FP) · AMP=${res.amp_branch?.status ?? "ok"} · memory_promote() stored ${res.promoted_memory_id || "pattern"} in fraud-confirmed-patterns.`
        );
      } else {
        setToastMessage(`Promotion response: ${JSON.stringify(res)}`);
      }
    } catch (err) {
      setToastMessage(
        `Promotion failed: ${err instanceof Error ? err.message : String(err)}`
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
      setToastMessage("Copied SAR evidence JSON to clipboard.");
    } catch {
      setToastMessage("Clipboard copy failed (permission denied).");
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
        onToggleNav={handleToggleNav}
        onSelectTab={setActiveTab}
        onTabKeyDown={handleTabKeyDown}
        onChangeSource={(next) => {
          setToastMessage("");
          setSource(next);
        }}
        onOpenCommandPalette={() => cmdDialogRef.current?.showModal()}
        onOpenSarModal={() => sarDialogRef.current?.showModal()}
        onToggleTour={() => {
          if (tourBeatIdx === null) handleSelectTourBeat(0);
          else setTourBeatIdx(null);
        }}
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
          onSelectScenario={handleSelectScenario}
        />

        <main className="content" id="main-content">
          <h1 className="visually-hidden" id="console-h1" tabIndex={-1}>
            MEKOSUN Fraud Operations and Collective Memory Console
          </h1>

          {tourBeatIdx !== null && (
            <GuidedTourBanner
              beatIdx={tourBeatIdx}
              onSelectBeat={handleSelectTourBeat}
              onClose={() => setTourBeatIdx(null)}
            />
          )}

          <ExecutiveKpiStrip report={report} />

          <div className="toast" id="promoteToast" role="status" aria-live="polite">
            {toastMessage}
          </div>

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
                activeCid={activeCid}
                stepCursor={stepCursor}
                selectedIdx={selectedIdx}
                isPlaying={isPlaying}
                speedMs={speedMs}
                isReplayingLive={isReplayingLive}
                isPromoting={isPromoting}
                sarBundle={sarBundle}
                displayedSarJson={displayedSarJson}
                artifactStatus={artifactStatus}
                copilotTab={copilotTab}
                onChangeCopilotTab={setCopilotTab}
                adjudications={adjudications}
                isAdjudicating={isAdjudicating}
                onAdjudicate={(dec, next) => void handleAdjudicate(dec, next)}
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
              <FrontierLabView report={report} />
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
              <MemoryFirewallView />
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
                onPromoteTtp={() => void handlePromoteTtp()}
                onNotify={setToastMessage}
              />
            </div>
          </div>
        </main>
      </div>

      <MobileNavDrawer
        drawerRef={drawerDialogRef}
        isOpen={drawerOpen}
        onOpenChange={setDrawerOpen}
        report={report}
        statusInfo={statusInfo}
        activeCid={activeCid}
        extraPromoted={extraPromoted}
        onSelectScenario={handleSelectScenario}
      />

      <CommandPaletteModal
        dialogRef={cmdDialogRef}
        report={report}
        onSelectScenario={handleSelectScenario}
        onSelectTab={setActiveTab}
        onToggleTheme={toggleScheme}
        onOpenSarModal={() => sarDialogRef.current?.showModal()}
      />

      <SarDossierModal
        dialogRef={sarDialogRef}
        sarBundle={sarBundle}
        displayedSarJson={displayedSarJson}
        artifactStatus={artifactStatus}
        onVerifyLiveArtifact={() => void handleVerifyLiveArtifact()}
        onCopySar={() => void handleCopySar()}
        onDownloadSar={handleDownloadSar}
      />

      <ShortcutsModal dialogRef={shortcutsDialogRef} />
    </div>
  );
}
