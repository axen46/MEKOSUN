import { useCallback, useEffect } from "react";

function getSystemScheme(): "light" | "dark" {
  if (typeof window === "undefined") return "dark";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function applyMetaContent(value: string | null): void {
  if (typeof document === "undefined") return;
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta) {
    meta.content = value === "light" || value === "dark" ? value : "light dark";
  }
}

export function useColorScheme() {
  useEffect(() => {
    if (typeof window === "undefined") return;
    const onStorage = (e: StorageEvent) => {
      if (e.key === "color-scheme") {
        applyMetaContent(e.newValue);
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const toggleScheme = useCallback(() => {
    const sys = getSystemScheme();
    let stored: string | null = null;
    try {
      stored = localStorage.getItem("color-scheme");
    } catch {
      stored = null;
    }
    const rendered = stored === "light" || stored === "dark" ? stored : sys;
    const target = rendered === "dark" ? "light" : "dark";
    try {
      if (target === sys) {
        localStorage.removeItem("color-scheme");
        applyMetaContent(null);
      } else {
        localStorage.setItem("color-scheme", target);
        applyMetaContent(target);
      }
    } catch {
      applyMetaContent(target);
    }
  }, []);

  return { toggleScheme };
}
