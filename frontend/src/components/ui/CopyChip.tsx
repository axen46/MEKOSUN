import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "lucide-react";

interface CopyChipProps {
  value: string;
  label?: string;
  title?: string;
}

export function CopyChip({ value, label, title }: CopyChipProps) {
  const [copied, setCopied] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
    };
  }, []);

  const handleCopy = async () => {
    try {
      await navigator.clipboard?.writeText(value);
      setCopied(true);
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      timerRef.current = window.setTimeout(() => {
        setCopied(false);
      }, 1500);
    } catch {
      /* ignore clipboard denial */
    }
  };

  return (
    <button
      type="button"
      className={`copy-chip${copied ? " copied" : ""}`}
      title={title ?? `Copy ${value}`}
      aria-label={copied ? `Copied ${value}` : title ?? `Copy ${value}`}
      onClick={(e) => {
        e.stopPropagation();
        void handleCopy();
      }}
    >
      <span className="copy-chip-text">{copied ? "Copied" : label ?? value}</span>
      {copied ? (
        <Check size={11} aria-hidden="true" />
      ) : (
        <Copy size={11} aria-hidden="true" />
      )}
    </button>
  );
}
