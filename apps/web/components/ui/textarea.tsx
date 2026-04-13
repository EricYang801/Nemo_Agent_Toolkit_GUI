import * as React from "react";

import { cn } from "@/lib/utils";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => {
  return (
    <textarea
      ref={ref}
      className={cn(
        "flex min-h-[120px] w-full rounded-md border border-line bg-white/[0.04] px-3 py-2 text-sm text-white outline-none",
        "placeholder:text-muted focus:border-accent",
        className,
      )}
      {...props}
    />
  );
});

Textarea.displayName = "Textarea";
