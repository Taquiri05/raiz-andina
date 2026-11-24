import { forwardRef } from "react";
import { cn } from "@/lib/utils";

const variants = {
  default: "bg-brand-accent text-brand-surface hover:bg-brand-accent-hover",
  outline: "border border-brand-wood bg-brand-surface text-brand-ink hover:border-brand-accent hover:text-brand-accent",
  orange: "bg-brand-accent text-brand-surface hover:bg-brand-accent-hover",
  gold: "bg-brand-gold text-brand-ink hover:bg-brand-wood",
  ghost: "text-brand-ink hover:bg-brand-orange-light",
  destructive: "bg-brand-error text-brand-surface hover:bg-brand-accent-hover",
};

const sizes = {
  sm: "min-h-11 px-3 text-sm",
  md: "min-h-12 px-4 text-sm",
  lg: "min-h-12 px-6 text-base",
  icon: "min-h-11 min-w-11",
};

export const Button = forwardRef(
  ({ className, variant = "default", size = "md", disabled, children, ...props }, ref) => (
    <button
      ref={ref}
      disabled={disabled}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-[10px] font-semibold",
        "transition duration-150 ease-out active:scale-[0.975]",
        "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2",
        "disabled:!bg-brand-cream disabled:!text-brand-muted disabled:!border-brand-line disabled:pointer-events-none",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  )
);
Button.displayName = "Button";
