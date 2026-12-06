import { useEffect, type RefObject } from "react";
import { Keyboard, X } from "lucide-react";

interface ShortcutsModalProps {
  dialogRef: RefObject<HTMLDialogElement | null>;
}

const SHORTCUTS = [
  ["⌘K / Ctrl+K", "Open quick jump & action Command Palette"],
  ["Space", "Play / pause incident replay timeline"],
  ["J / K", "Select next / previous kill-chain event step"],
  ["[ / ]", "Jump to previous / next incident scenario"],
  ["1 / 2 / 3", "Switch Copilot tab (Explain / Spans / SAR)"],
  ["S", "Seal & approve active event verdict (CONFIRMED_FRAUD)"],
  ["O", "Override active event as benign (FALSE_POSITIVE)"],
  ["E", "Toggle Executive Summary / Forensic View Mode"],
  ["F", "Toggle Focus Mode (hide KPI strip & sidebar)"],
  ["L", "Copy shareable deep-link URL to active step"],
  ["?", "Open or dismiss this keyboard shortcuts reference"],
] as const;

export function ShortcutsModal({ dialogRef }: ShortcutsModalProps) {
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || "closedBy" in HTMLDialogElement.prototype) return;

    const isOutside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    };

    let pressedOutside = false;
    const onDown = (e: PointerEvent) => {
      pressedOutside = isOutside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && isOutside(e)) dialog.close();
    };
    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, [dialogRef]);

  return (
    <dialog
      ref={dialogRef}
      id="shortcutsModal"
      className="cmd-dialog"
      {...({ closedby: "any" } as Record<string, unknown>)}
      aria-labelledby="shortcutsTitle"
    >
      <div className="cmd-head">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Keyboard size={16} aria-hidden="true" style={{ color: "var(--accent-bright)" }} />
          <h1
            id="shortcutsTitle"
            style={{ fontSize: "0.9375rem", fontWeight: 700, margin: 0 }}
          >
            Fraud Analyst Keyboard Shortcuts
          </h1>
        </div>
        <form method="dialog">
          <button
            type="submit"
            className="btn sm"
            aria-label="Close keyboard shortcuts"
            autoFocus
          >
            <X size={14} aria-hidden="true" /> Esc
          </button>
        </form>
      </div>

      <div className="shortcuts-grid">
        {SHORTCUTS.map(([keys, desc]) => (
          <div key={keys} className="shortcut-row">
            <kbd className="kbd-hint">{keys}</kbd>
            <span>{desc}</span>
          </div>
        ))}
      </div>
    </dialog>
  );
}
