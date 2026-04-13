import * as React from "react";

import { cn } from "@/lib/utils";

export function Badge({
  className,
  tone = "default",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  tone?: "default" | "success" | "warning" | "danger";
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide",
        tone === "default" && "border-line bg-white/[0.04] text-muted",
        tone === "success" && "border-accent/60 bg-accent/10 text-accent",
        tone === "warning" && "border-warning/60 bg-warning/10 text-warning",
        tone === "danger" && "border-danger/60 bg-danger/10 text-danger",
        className,
      )}
      {...props}
    />
  );
}
