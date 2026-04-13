import * as React from "react";

import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "secondary" | "ghost" | "danger";
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "default", ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(
          "inline-flex h-10 items-center justify-center rounded-md border px-4 text-sm font-medium transition-colors",
          "disabled:cursor-not-allowed disabled:opacity-60",
          variant === "default" && "border-accent bg-accent text-black hover:bg-[#2fc58e]",
          variant === "secondary" && "border-line bg-white/[0.05] text-white hover:bg-white/[0.09]",
          variant === "ghost" &&
            "border-transparent bg-transparent text-muted hover:bg-white/[0.05]",
          variant === "danger" && "border-danger/70 bg-danger/10 text-danger hover:bg-danger/20",
          className,
        )}
        {...props}
      />
    );
  },
);

Button.displayName = "Button";
