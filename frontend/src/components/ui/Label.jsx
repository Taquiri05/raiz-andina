import { Children, cloneElement, isValidElement, useId } from "react";
import { cn } from "@/lib/utils";

export function Label({ className, children, required, ...props }) {
  return (
    <label
      className={cn("text-sm font-bold text-brand-ink mb-1 block", className)}
      {...props}
    >
      {children}
      {required && <span className="text-brand-error ml-1">*</span>}
    </label>
  );
}

export function FormError({ id, message }) {
  if (!message) return null;
  return (
    <p id={id} role="alert" className="text-sm text-brand-error mt-1">
      {message}
    </p>
  );
}

export function FormField({ id, label, error, required, children }) {
  const reactId = useId();
  const control = Children.only(children);
  const propsControl = isValidElement(control) ? control.props : {};
  const controlId = id || propsControl.id || propsControl.name || `campo-${reactId.replaceAll(":", "")}`;
  const errorId = error ? `${controlId}-error` : undefined;
  const describedBy = [propsControl["aria-describedby"], errorId].filter(Boolean).join(" ") || undefined;
  const controlConA11y = isValidElement(control)
    ? cloneElement(control, {
        id: controlId,
        "aria-invalid": error ? true : propsControl["aria-invalid"],
        "aria-describedby": describedBy,
      })
    : children;

  return (
    <div className="space-y-1">
      {label && <Label htmlFor={controlId} required={required}>{label}</Label>}
      {controlConA11y}
      <FormError id={errorId} message={error} />
    </div>
  );
}
