import * as React from "react";

import { cn } from "@/lib/utils";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => {
  return (
    <input
      ref={ref}
      className={cn(
        "flex h-10 w-full rounded-md border border-line bg-white/[0.04] px-3 text-sm text-white outline-none ring-0",
        "placeholder:text-muted focus:border-accent",
        className,
      )}
      {...props}
    />
  );
});

Input.displayName = "Input";
