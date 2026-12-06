import type { KeyboardEvent as ReactKeyboardEvent, RefObject } from "react";
import {
  Activity,
  Command,
  Compass,
  ExternalLink,
  FileCheck2,
  FlaskConical,
  GraduationCap,
  Keyboard,
  Maximize2,
  Menu,
  Minimize2,
  Moon,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  ShieldAlert,
  ShieldCheck,
  Sun,
} from "lucide-react";
import type {
  EvalReport,
  ReportSource,
  StatusResponse,
  WorkspaceTabId,
} from "../../types/domain";

export const WORKSPACE_TABS: ReadonlyArray<{
  id: WorkspaceTabId;
  domId: string;
  panelId: string;
  label: string;
  shortLabel: string;
  titlePrefix: string;
  icon: typeof Activity;
}> = [
  {
    id: "replay",
    domId: "tab-replay",
    panelId: "panel-replay",
    label: "Incident Replay",
    shortLabel: "Replay",
    titlePrefix: "Incident Replay",
    icon: Activity,
  },
  {
    id: "intelligence",
    domId: "tab-ring",
    panelId: "panel-ring",
    label: "Ring & Benchmarks",
    shortLabel: "Rings",
    titlePrefix: "Archetype Matrix & Fraud Rings",
    icon: Network,
  },
  {
    id: "frontier",
    domId: "tab-v2lab",
    panelId: "panel-v2lab",
    label: "APP & KYA Lab",
    shortLabel: "V2 Lab",
    titlePrefix: "V2 Frontier Lab",
    icon: FlaskConical,
  },
  {
    id: "sandbox",
    domId: "tab-sandbox",
    panelId: "panel-sandbox",
    label: "Firewall Sandbox",
    shortLabel: "Firewall",
    titlePrefix: "TMA-NM Firewall Sandbox",
    icon: ShieldAlert,
  },
  {
    id: "governance",
    domId: "tab-selflearning",
    panelId: "panel-selflearning",
    label: "Self-Learning",
    shortLabel: "Meko SL",
    titlePrefix: "Meko Self-Learning & Governance",
    icon: GraduationCap,
  },
];

interface TopCommandBarProps {
  tablistRef: RefObject<HTMLDivElement | null>;
  activeTab: WorkspaceTabId;
  source: ReportSource;
  report: EvalReport | null;
  statusInfo: StatusResponse | null;
  sidebarCollapsed: boolean;
  drawerOpen: boolean;
  tourActive: boolean;
  focusMode?: boolean;
  onToggleNav: () => void;
  onSelectTab: (tabId: WorkspaceTabId) => void;
  onTabKeyDown: (e: ReactKeyboardEvent<HTMLDivElement>) => void;
  onChangeSource: (source: ReportSource) => void;
  onOpenCommandPalette: () => void;
  onOpenSarModal: () => void;
  onToggleTour: () => void;
  onToggleFocusMode?: () => void;
  onOpenShortcuts: () => void;
  onToggleTheme: () => void;
}

export function TopCommandBar({
  tablistRef,
  activeTab,
  source,
  report,
  statusInfo,
  sidebarCollapsed,
  drawerOpen,
  tourActive,
  focusMode = false,
  onToggleNav,
  onSelectTab,
  onTabKeyDown,
  onChangeSource,
  onOpenCommandPalette,
  onOpenSarModal,
  onToggleTour,
  onToggleFocusMode,
  onOpenShortcuts,
  onToggleTheme,
}: TopCommandBarProps) {
  const m = report?.meko_collective;
  const catchText = m ? `${m.caught_before_payout}/${m.attack_targets_total}` : "…";

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="btn sm nav-toggle-btn"
          id="drawer-open"
          aria-label={sidebarCollapsed ? "Expand incident sidebar" : "Toggle incident sidebar"}
          aria-expanded={drawerOpen || !sidebarCollapsed}
          title={sidebarCollapsed ? "Show incident sidebar" : "Toggle incident sidebar"}
          onClick={onToggleNav}
        >
          <Menu size={16} className="nav-icon-mobile" aria-hidden="true" />
          {sidebarCollapsed ? (
            <PanelLeftOpen size={16} className="nav-icon-desktop" aria-hidden="true" />
          ) : (
            <PanelLeftClose size={16} className="nav-icon-desktop" aria-hidden="true" />
          )}
        </button>

        <div className="brand">
          <div className="brand-icon" aria-hidden="true">
            <ShieldCheck size={17} strokeWidth={2.2} aria-hidden="true" />
          </div>
          <div>
            <div className="brand-title-row">
              <span className="brand-title">MEKOSUN</span>
              <span className="version-pill">{catchText} Caught</span>
            </div>
            <span className="brand-sub">Fraud Ops Workbench</span>
          </div>
        </div>
      </div>

      <div className="topbar-center">
        <div
          ref={tablistRef}
          className="workspace-tabs"
          role="tablist"
          aria-label="Operations workspaces"
          onKeyDown={onTabKeyDown}
          {...({ focusgroup: "tablist nomemory" } as Record<string, unknown>)}
        >
          {WORKSPACE_TABS.map((tab) => {
            const isSelected = activeTab === tab.id;
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                id={tab.domId}
                aria-selected={isSelected}
                onClick={(e) => {
                  onSelectTab(tab.id);
                  e.currentTarget.scrollIntoView?.({
                    block: "nearest",
                    inline: "nearest",
                  });
                }}
                {...(isSelected
                  ? ({ focusgroupstart: "" } as Record<string, unknown>)
                  : {})}
              >
                <Icon size={14} aria-hidden="true" />
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="topbar-right">
        <button
          type="button"
          className="btn sm"
          id="cmdPaletteBtn"
          aria-label="Search ⌘K command palette"
          onClick={onOpenCommandPalette}
        >
          <Command size={13} aria-hidden="true" />
          <span className="btn-label-hide-lg">Search</span>
          <span className="kbd-hint" aria-hidden="true">
            ⌘K
          </span>
        </button>

        <label htmlFor="sourceSelect" className="visually-hidden">
          Evaluation dataset source
        </label>
        <select
          className="speed-select"
          id="sourceSelect"
          name="report_source"
          value={source}
          onChange={(e) => onChangeSource(e.target.value as ReportSource)}
        >
          <option value="full">2,600-Event V2</option>
          <option value="live" disabled={statusInfo ? !statusInfo.has_live_report : false}>
            Live Meko Cloud
          </option>
        </select>

        <button
          type="button"
          className="btn sm"
          id="openSarModalBtn"
          aria-label="SAR and audit trace dossier"
          onClick={onOpenSarModal}
        >
          <FileCheck2 size={14} aria-hidden="true" />
          <span className="btn-label-hide-sm">SAR</span>
        </button>

        <button
          type="button"
          className={`btn sm${tourActive ? " primary" : ""}`}
          id="guidedTourBtn"
          aria-label="Guided platform story tour"
          aria-pressed={tourActive}
          onClick={onToggleTour}
        >
          <Compass size={14} aria-hidden="true" />
          <span className="btn-label-hide-lg">Tour</span>
        </button>

        {onToggleFocusMode && (
          <button
            type="button"
            className={`btn sm${focusMode ? " primary" : ""}`}
            id="focusModeBtn"
            aria-label="Toggle focus mode"
            aria-pressed={focusMode}
            title={focusMode ? "Exit Focus Mode (F)" : "Focus Mode — expand workspace (F)"}
            onClick={onToggleFocusMode}
          >
            {focusMode ? (
              <Minimize2 size={14} aria-hidden="true" />
            ) : (
              <Maximize2 size={14} aria-hidden="true" />
            )}
          </button>
        )}

        <button
          type="button"
          className="btn sm"
          id="shortcutsBtn"
          aria-label="Keyboard shortcuts reference"
          title="Keyboard shortcuts (?)"
          onClick={onOpenShortcuts}
        >
          <Keyboard size={14} aria-hidden="true" />
        </button>

        <a
          className="btn sm"
          id="cloudPortalLink"
          href={statusInfo?.cloud_url || "https://cloud.mekodata.ai/datapacks"}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Open Meko Cloud Portal"
        >
          <ExternalLink size={13} aria-hidden="true" />
        </a>

        <button
          type="button"
          className="btn sm"
          id="themeBtn"
          title="Switch color theme"
          onClick={onToggleTheme}
        >
          <span className="theme-label-light" style={{ alignItems: "center", gap: 4 }}>
            <Sun size={14} aria-hidden="true" />
            <span className="btn-label-hide-lg">Light</span>
          </span>
          <span className="theme-label-dark" style={{ alignItems: "center", gap: 4 }}>
            <Moon size={14} aria-hidden="true" />
            <span className="btn-label-hide-lg">Dark</span>
          </span>
        </button>
      </div>
    </header>
  );
}
