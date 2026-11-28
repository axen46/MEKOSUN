import { useEffect, useId, useMemo, useState, type RefObject } from "react";
import { ArrowRight, Command, Search, X } from "lucide-react";
import { SHOWCASE_SCENARIOS } from "../../constants/scenarios";
import type { EvalReport, WorkspaceTabId } from "../../types/domain";
import { WORKSPACE_TABS } from "../layout/TopCommandBar";

interface CommandItem {
  id: string;
  group: string;
  label: string;
  hint: string;
  run: () => void;
}

interface CommandPaletteModalProps {
  dialogRef: RefObject<HTMLDialogElement | null>;
  report: EvalReport | null;
  onSelectScenario: (cid: string) => void;
  onSelectTab: (tab: WorkspaceTabId) => void;
  onToggleTheme: () => void;
  onOpenSarModal: () => void;
}

export function CommandPaletteModal({
  dialogRef,
  report,
  onSelectScenario,
  onSelectTab,
  onToggleTheme,
  onOpenSarModal,
}: CommandPaletteModalProps) {
  const titleId = useId();
  const inputId = useId();
  const [query, setQuery] = useState("");
  const [cursor, setCursor] = useState(0);

  const items = useMemo<CommandItem[]>(() => {
    const walkthroughs = report?.meko_collective.trace_walkthroughs;
    const scenarioItems: CommandItem[] = SHOWCASE_SCENARIOS.filter((s) =>
      walkthroughs ? Boolean(walkthroughs[s.cid]) : true
    ).map((s) => ({
      id: `sc-${s.cid}`,
      group: "Incident",
      label: `${s.cid} · ${s.name}`,
      hint: s.accountSummary,
      run: () => onSelectScenario(s.cid),
    }));

    const tabItems: CommandItem[] = WORKSPACE_TABS.map((t) => ({
      id: `tab-${t.id}`,
      group: "Workspace",
      label: t.label,
      hint: t.titlePrefix,
      run: () => onSelectTab(t.id),
    }));

    const actionItems: CommandItem[] = [
      {
        id: "act-sar",
        group: "Action",
        label: "Open Regulatory SAR Evidence Modal",
        hint: "Inspect & verify Meko artifact_get",
        run: onOpenSarModal,
      },
      {
        id: "act-theme",
        group: "Action",
        label: "Toggle Dark / Light Color Theme",
        hint: "Switch console appearance",
        run: onToggleTheme,
      },
    ];

    const all = [...scenarioItems, ...tabItems, ...actionItems];
    const q = query.trim().toLowerCase();
    if (!q) return all;
    return all.filter((it) =>
      `${it.group} ${it.label} ${it.hint}`.toLowerCase().includes(q)
    );
  }, [report, query, onSelectScenario, onSelectTab, onOpenSarModal, onToggleTheme]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const onClose = () => {
      dialog.returnValue = "";
      setQuery("");
      setCursor(0);
    };
    dialog.addEventListener("close", onClose);
    if ("closedBy" in HTMLDialogElement.prototype) {
      return () => dialog.removeEventListener("close", onClose);
    }
    const isOutside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    };
    let pressedOut = false;
    const onDown = (e: PointerEvent) => {
      pressedOut = isOutside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOut && isOutside(e)) dialog.close();
    };
    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("close", onClose);
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, [dialogRef]);

  const executeItem = (item: CommandItem) => {
    dialogRef.current?.close();
    item.run();
  };

  return (
    <dialog
      ref={dialogRef}
      id="commandPaletteModal"
      className="cmd-dialog"
      aria-labelledby={titleId}
      {...({ closedby: "any" } as Record<string, unknown>)}
    >
      <div className="dialog-inner">
        <div className="dialog-head">
          <h1 id={titleId} style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Command size={16} aria-hidden="true" />
            Quick Jump Command Palette
          </h1>
          <form method="dialog">
            <button type="submit" className="btn sm" aria-label="Close command palette">
              Esc <X size={13} aria-hidden="true" />
            </button>
          </form>
        </div>

        <search className="sidebar-search" style={{ marginBlockEnd: 0 }}>
          <label htmlFor={inputId} className="visually-hidden">
            Search incidents, workspaces, or commands
          </label>
          <Search size={14} className="sidebar-search-icon" aria-hidden="true" />
          <input
            id={inputId}
            type="search"
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setCursor(0);
            }}
            onKeyDown={(e) => {
              if (items.length === 0) return;
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setCursor((c) => (c + 1) % items.length);
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setCursor((c) => (c - 1 + items.length) % items.length);
              } else if (e.key === "Enter") {
                e.preventDefault();
                const picked = items[cursor] ?? items[0];
                if (picked) executeItem(picked);
              }
            }}
            placeholder="Jump to scenario (e.g. APP-G-01), workspace, or action…"
            autoComplete="off"
          />
        </search>

        <div className="cmd-list" role="listbox" aria-label="Command search results">
          {items.length === 0 ? (
            <div className="sim-placeholder">No matching incidents or workspaces.</div>
          ) : (
            items.map((item, idx) => (
              <button
                key={item.id}
                type="button"
                role="option"
                className="cmd-item"
                aria-selected={idx === cursor}
                onClick={() => executeItem(item)}
              >
                <div style={{ minInlineSize: 0 }}>
                  <div style={{ fontWeight: 600, fontSize: "0.8125rem" }}>
                    {item.label}
                  </div>
                  <div style={{ fontSize: "0.71875rem", color: "var(--text-secondary)" }}>
                    {item.hint}
                  </div>
                </div>
                <span className="chip blue" style={{ flexShrink: 0 }}>
                  {item.group} <ArrowRight size={10} style={{ verticalAlign: "middle" }} aria-hidden="true" />
                </span>
              </button>
            ))
          )}
        </div>
      </div>
    </dialog>
  );
}
