import { cn } from "@/lib/utils";

const variants = {
  default: "bg-brand-orange-light text-brand-ink",
  success: "bg-brand-surface text-brand-success border border-brand-success",
  warning: "bg-brand-gold text-brand-ink",
  danger: "bg-brand-surface text-brand-error border border-brand-error",
  info: "bg-brand-surface text-brand-ink border border-brand-line",
};

export function Badge({ className, variant = "default", children, ...props }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-3 py-1.5 text-sm font-bold leading-none",
        variants[variant],
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
}
