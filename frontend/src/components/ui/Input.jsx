import { forwardRef } from "react";
import { cn } from "@/lib/utils";

export const Input = forwardRef(({ className, error, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      "flex min-h-12 w-full rounded-[10px] border border-brand-field bg-brand-surface px-3 py-2 text-sm font-medium text-brand-ink",
      "placeholder:text-brand-muted focus:outline-none focus:ring-[3px] focus:ring-brand-accent focus:ring-offset-2 focus:border-brand-accent",
      "disabled:cursor-not-allowed disabled:bg-brand-cream disabled:text-brand-muted",
      error && "border-brand-error focus:ring-brand-error",
      className
    )}
    {...props}
  />
));
Input.displayName = "Input";

export const Textarea = forwardRef(({ className, error, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      "flex min-h-[80px] w-full rounded-[10px] border border-brand-field bg-brand-surface px-3 py-2 text-sm font-medium text-brand-ink",
      "placeholder:text-brand-muted focus:outline-none focus:ring-[3px] focus:ring-brand-accent focus:ring-offset-2 focus:border-brand-accent",
      "disabled:cursor-not-allowed disabled:bg-brand-cream disabled:text-brand-muted resize-none",
      error && "border-brand-error focus:ring-brand-error",
      className
    )}
    {...props}
  />
));
Textarea.displayName = "Textarea";
