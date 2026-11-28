import { useEffect, type RefObject } from "react";

export function useToolbarRovingFallback(toolbarRef: RefObject<HTMLDivElement | null>): void {
  useEffect(() => {
    if (typeof window === "undefined" || typeof HTMLElement === "undefined") return;
    if ("focusGroup" in HTMLElement.prototype) return;
    const bar = toolbarRef.current;
    if (!bar) return;

    const getItems = () => Array.from(bar.querySelectorAll<HTMLElement>("button, select"));
    const initItems = getItems();
    initItems.forEach((el, idx) => {
      el.tabIndex = idx === 0 ? 0 : -1;
    });

    const onFocusIn = (e: FocusEvent) => {
      const target = e.target as HTMLElement | null;
      const items = getItems();
      if (target && items.includes(target)) {
        items.forEach((b) => {
          b.tabIndex = b === target ? 0 : -1;
        });
      }
    };

    const onKeyDown = (e: KeyboardEvent) => {
      const items = getItems();
      const idx = items.indexOf(document.activeElement as HTMLElement);
      if (idx < 0 || items.length === 0) return;
      const rtl = getComputedStyle(bar).direction === "rtl";
      const step =
        e.key === "ArrowRight"
          ? rtl
            ? -1
            : 1
          : e.key === "ArrowLeft"
            ? rtl
              ? 1
              : -1
            : null;
      let targetIdx: number | null = null;
      if (step !== null) targetIdx = (idx + step + items.length) % items.length;
      else if (e.key === "Home") targetIdx = 0;
      else if (e.key === "End") targetIdx = items.length - 1;
      if (targetIdx !== null) {
        e.preventDefault();
        items[targetIdx]?.focus();
      }
    };

    bar.addEventListener("focusin", onFocusIn);
    bar.addEventListener("keydown", onKeyDown);
    return () => {
      bar.removeEventListener("focusin", onFocusIn);
      bar.removeEventListener("keydown", onKeyDown);
    };
  }, [toolbarRef]);
}
