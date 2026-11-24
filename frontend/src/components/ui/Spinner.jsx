import { CircleAlert, CircleCheck, Info, TriangleAlert } from "lucide-react";
import { cn } from "@/lib/utils";

export function Spinner({ className, size = "md", label = "Cargando" }) {
  const sizes = { sm: "h-4 w-4", md: "h-6 w-6", lg: "h-8 w-8" };
  return (
    <span role="status" aria-label={label} className="inline-flex">
      <span
        aria-hidden="true"
        className={cn(
          "animate-spin rounded-full border-2 border-brand-accent border-t-transparent",
          sizes[size],
          className
        )}
      />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export function LoadingPage({ message = "Cargando..." }) {
  return (
    <div className="flex flex-col items-center justify-center min-h-[40vh] gap-4">
      <Spinner size="lg" />
      <p className="text-brand-muted">{message}</p>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 text-center">
      {Icon && <Icon className="h-12 w-12 text-brand-accent mb-4" />}
      <h3 className="text-lg font-semibold text-brand-ink font-display">{title}</h3>
      {description && <p className="text-brand-muted mt-2 max-w-md">{description}</p>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

export function Alert({ variant = "error", children, className, ...props }) {
  const styles = {
    error: "border-2 border-brand-error bg-brand-surface text-brand-error",
    success: "border-2 border-brand-success bg-brand-success/10 text-brand-ink",
    info: "border border-brand-line bg-brand-surface text-brand-ink",
    warning: "border-2 border-brand-gold bg-brand-surface text-brand-ink",
  };
  const iconos = { error: CircleAlert, success: CircleCheck, info: Info, warning: TriangleAlert };
  const colorIcono = { error: "text-brand-error", success: "text-brand-success", info: "text-brand-accent", warning: "text-brand-warning" };
  const Icono = iconos[variant] || Info;
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      aria-live={variant === "error" ? "assertive" : "polite"}
      className={cn("flex items-start gap-3 rounded-lg p-4 text-base font-medium", styles[variant], className)}
      {...props}
    >
      <Icono className={cn("mt-0.5 h-6 w-6 shrink-0", colorIcono[variant])} aria-hidden="true" />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
