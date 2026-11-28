import { forwardRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, Eye, EyeOff } from "lucide-react";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import "./auth.css";

export function AuthLayout({ title, description, children, footer }) {
  return (
    <main className="auth-page">
      <section className="auth-panel" aria-labelledby="auth-title">
        <header className="auth-header">
          <img className="auth-logo" src="/brand/icon-192.png" width="96" height="96" alt="Raíz Andina" />
          <h1 id="auth-title">{title}</h1>
          <span className="auth-divider" aria-hidden="true"><span /></span>
          <p>{description}</p>
        </header>
        {children}
        {footer && <footer className="auth-footer">{footer}</footer>}
      </section>
    </main>
  );
}

export const AuthInput = forwardRef(function AuthInput(
  { icon: Icon, control: Control = Input, type, visibilityTarget = "contraseña", ...props }, ref,
) {
  const [visible, setVisible] = useState(false);
  const password = type === "password";
  const VisibilityIcon = visible ? EyeOff : Eye;

  return (
    <div className={password ? "auth-input auth-input-password" : "auth-input"}>
      <Icon className="auth-input-icon" aria-hidden="true" />
      <Control {...props} ref={ref} type={visible ? "text" : type} />
      {password && (
        <button
          type="button"
          className="auth-visibility"
          aria-label={`${visible ? "Ocultar" : "Mostrar"} ${visibilityTarget}`}
          aria-controls={props.id}
          onClick={() => setVisible((value) => !value)}
        >
          <VisibilityIcon aria-hidden="true" />
        </button>
      )}
    </div>
  );
});

export function AuthSubmit({ loading, pending, children }) {
  return (
    <button className="auth-primary" type="submit" disabled={loading}>
      {loading ? <><Spinner size="sm" label={pending} /><span aria-hidden="true">{pending}</span></> : (
        <>{children}<ArrowRight aria-hidden="true" /></>
      )}
    </button>
  );
}

export function AuthLink({ to, back = false, primary = false, children }) {
  return (
    <Link to={to} className={primary ? "auth-primary" : "auth-link"}>
      {back && <ArrowLeft aria-hidden="true" />}
      {children}
      {primary && <ArrowRight aria-hidden="true" />}
    </Link>
  );
}
