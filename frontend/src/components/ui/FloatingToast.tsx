import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";

export interface ToastState {
  id: number;
  message: string;
  variant: "success" | "info" | "warning" | "error";
  actionLabel?: string;
  onAction?: () => void;
}

interface FloatingToastProps {
  toast: ToastState | null;
  onDismiss: () => void;
}

const VARIANT_ICON = {
  success: CheckCircle2,
  info: Info,
  warning: AlertTriangle,
  error: XCircle,
} as const;

export function FloatingToast({ toast, onDismiss }: FloatingToastProps) {
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    setPaused(false);
  }, [toast?.id]);

  useEffect(() => {
    if (!toast || paused) return;
    const timer = window.setTimeout(() => {
      onDismiss();
    }, 6500);
    return () => window.clearTimeout(timer);
  }, [toast, paused, onDismiss]);

  if (!toast) {
    return (
      <div
        className="floating-toast-host"
        id="promoteToast"
        role="status"
        aria-live="polite"
      />
    );
  }

  const Icon = VARIANT_ICON[toast.variant];

  return (
    <div
      className="floating-toast-host"
      id="promoteToast"
      role="status"
      aria-live="polite"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocusCapture={() => setPaused(true)}
      onBlurCapture={() => setPaused(false)}
    >
      <div className={`floating-toast is-${toast.variant}`}>
        <Icon size={16} className="floating-toast-icon" aria-hidden="true" />
        <span className="floating-toast-msg">{toast.message}</span>
        {toast.actionLabel && toast.onAction && (
          <button
            type="button"
            className="btn sm toast-action-btn"
            onClick={() => {
              const fn = toast.onAction;
              onDismiss();
              fn?.();
            }}
          >
            {toast.actionLabel}
          </button>
        )}
        <button
          type="button"
          className="btn sm toast-close-btn"
          aria-label="Dismiss notification"
          onClick={onDismiss}
        >
          <X size={13} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}
