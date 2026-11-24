import { forwardRef } from "react";
import { cn } from "@/lib/utils";

export const Select = forwardRef(({ className, error, children, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      "flex min-h-12 w-full rounded-[10px] border border-brand-field bg-brand-surface px-3 py-2 text-sm text-brand-ink",
      "focus:outline-none focus:ring-[3px] focus:ring-brand-accent focus:ring-offset-2 focus:border-brand-accent",
      "disabled:cursor-not-allowed disabled:bg-brand-cream disabled:text-brand-muted",
      error && "border-brand-error focus:ring-brand-error",
      className
    )}
    {...props}
  >
    {children}
  </select>
));
Select.displayName = "Select";
