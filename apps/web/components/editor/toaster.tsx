"use client";

import { useEffect } from "react";
import { CheckCircle2, CircleAlert, Info, X } from "lucide-react";

import { useEditorStore } from "@/store/editor-store";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

function ToastIcon({ tone }: { tone: "success" | "error" | "info" }) {
  if (tone === "success") return <CheckCircle2 className="h-4 w-4 text-accent" />;
  if (tone === "error") return <CircleAlert className="h-4 w-4 text-danger" />;
  return <Info className="h-4 w-4 text-warning" />;
}

export function Toaster() {
  const toasts = useEditorStore((state) => state.toasts);
  const dismissToast = useEditorStore((state) => state.dismissToast);

  useEffect(() => {
    const timers = toasts.map((toast) => window.setTimeout(() => dismissToast(toast.id), 4200));
    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
    };
  }, [toasts, dismissToast]);

  if (toasts.length === 0) return null;

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[360px] max-w-[calc(100vw-24px)] flex-col gap-2">
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={cn(
            "pointer-events-auto rounded-md border bg-panel px-3 py-3 shadow-panel",
            toast.tone === "success" && "border-accent/50",
            toast.tone === "error" && "border-danger/50",
            toast.tone === "info" && "border-warning/50",
          )}
        >
          <div className="flex items-start gap-3">
            <ToastIcon tone={toast.tone} />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold">{toast.title}</p>
              {toast.detail ? (
                <p className="mt-1 break-words text-xs text-muted">{toast.detail}</p>
              ) : null}
            </div>
            <Button variant="ghost" className="h-7 w-7 px-0" onClick={() => dismissToast(toast.id)}>
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>
      ))}
    </div>
  );
}
