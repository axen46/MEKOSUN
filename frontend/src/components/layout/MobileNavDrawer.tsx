import { useCallback, useEffect, useRef, type RefObject } from "react";
import { X } from "lucide-react";
import { IncidentQueueContent, type IncidentQueuePanelProps } from "./AppSidebar";

interface MobileNavDrawerProps extends IncidentQueuePanelProps {
  drawerRef: RefObject<HTMLDialogElement | null>;
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
}

export function MobileNavDrawer({
  drawerRef,
  isOpen,
  onOpenChange,
  onSelectScenario,
  ...queueProps
}: MobileNavDrawerProps) {
  const scrollerRef = useRef<HTMLDivElement>(null);
  const sheetRef = useRef<HTMLElement>(null);
  const closeTimerRef = useRef<number | null>(null);

  const clearCloseTimer = useCallback(() => {
    if (closeTimerRef.current !== null) {
      window.clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
  }, []);

  const closeImmediately = useCallback(() => {
    clearCloseTimer();
    if (drawerRef.current?.open) {
      drawerRef.current.close();
    }
    onOpenChange(false);
  }, [clearCloseTimer, drawerRef, onOpenChange]);

  const scrollClosed = useCallback(() => {
    const scroller = scrollerRef.current;
    const reducedMotion =
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!scroller || scroller.offsetWidth === 0 || reducedMotion) {
      closeImmediately();
      return;
    }
    scroller.scrollTo({ left: scroller.offsetWidth, behavior: "auto" });
    clearCloseTimer();
    // Deterministic close fallback if IntersectionObserver misses smooth-scroll end
    closeTimerRef.current = window.setTimeout(() => {
      closeImmediately();
    }, 380);
  }, [clearCloseTimer, closeImmediately]);

  useEffect(() => {
    const drawer = drawerRef.current;
    const scroller = scrollerRef.current;
    const sheet = sheetRef.current;
    if (!drawer || !scroller || !sheet || typeof IntersectionObserver === "undefined") {
      return;
    }

    const visibleThreshold = 1 / Math.max(1, window.innerWidth);
    const observer = new IntersectionObserver(
      (entries) => {
        const latest = entries[entries.length - 1];
        if (!latest) return;
        if (latest.intersectionRatio < visibleThreshold && drawer.open) {
          drawer.close();
          onOpenChange(false);
        } else if (latest.intersectionRatio === 1) {
          onOpenChange(true);
        }
      },
      { root: drawer, threshold: [visibleThreshold, 1] }
    );
    observer.observe(sheet);

    const onScrollFallback = () => {
      if (CSS.supports("animation-timeline", "scroll()")) return;
      const denom = Math.max(1, sheet.offsetWidth);
      const ratio = Math.max(0, Math.min(1, 1 - scroller.scrollLeft / denom));
      drawer.style.setProperty("--drawer-backdrop", String(ratio));
    };
    scroller.addEventListener("scroll", onScrollFallback, { passive: true });

    const onCancel = (e: Event) => {
      if (e.cancelable) {
        e.preventDefault();
        scrollClosed();
      }
    };
    drawer.addEventListener("cancel", onCancel);

    return () => {
      observer.disconnect();
      scroller.removeEventListener("scroll", onScrollFallback);
      drawer.removeEventListener("cancel", onCancel);
    };
  }, [drawerRef, onOpenChange, scrollClosed]);

  useEffect(() => {
    if (!isOpen) return;
    const drawer = drawerRef.current;
    const scroller = scrollerRef.current;
    if (!drawer || !scroller) return;
    if (!drawer.open) {
      drawer.showModal();
    }
    let cancelled = false;
    const animateIn = async () => {
      if (!CSS.supports("scroll-initial-target", "nearest")) {
        scroller.scrollTo({ left: scroller.offsetWidth, behavior: "instant" });
        await new Promise<void>((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(() => resolve()))
        );
      }
      if (!cancelled) {
        scroller.scrollTo({ left: 0, behavior: "auto" });
      }
    };
    void animateIn();
    return () => {
      cancelled = true;
    };
  }, [isOpen, drawerRef]);

  useEffect(() => {
    if (!isOpen && drawerRef.current?.open) {
      closeImmediately();
    }
  }, [isOpen, drawerRef, closeImmediately]);

  useEffect(() => {
    return () => clearCloseTimer();
  }, [clearCloseTimer]);

  return (
    <dialog
      ref={drawerRef}
      id="mobile-nav-drawer"
      className="Drawer"
      aria-label="Incident navigation drawer"
      onClose={() => onOpenChange(false)}
      onClick={(e) => {
        if (sheetRef.current && !sheetRef.current.contains(e.target as Node)) {
          scrollClosed();
        }
      }}
    >
      <div ref={scrollerRef} className="Drawer-scroller">
        <nav ref={sheetRef} className="Drawer-sheet" aria-label="Mobile incident queue">
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 8,
            }}
          >
            <span className="brand-title">MEKOSUN Incidents</span>
            <button
              type="button"
              className="btn sm Drawer-close"
              aria-label="Close navigation menu"
              autoFocus
              onClick={closeImmediately}
            >
              <X size={14} aria-hidden="true" />
            </button>
          </div>
          <IncidentQueueContent
            {...queueProps}
            onSelectScenario={(cid) => {
              onSelectScenario(cid);
              scrollClosed();
            }}
          />
        </nav>
      </div>
    </dialog>
  );
}
