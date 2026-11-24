import { Component } from "react";
import { AlertTriangle, RotateCw } from "lucide-react";
import { Button } from "@/components/ui/Button";

/** Mensaje que se ve cuando una sección falla al dibujarse, en lugar de una pantalla en blanco. */
export function FallbackError({ onRecargar }) {
  return (
    <div role="alert" data-error-seccion className="mx-auto my-10 flex max-w-lg flex-col items-center gap-4 rounded-xl border border-brand-line bg-brand-surface p-8 text-center shadow-card">
      <span className="flex h-14 w-14 items-center justify-center rounded-full bg-brand-cream">
        <AlertTriangle className="h-7 w-7 text-brand-error" aria-hidden="true" />
      </span>
      <h2 className="font-display text-2xl font-extrabold text-brand-ink">Algo salió mal en esta sección</h2>
      <p className="text-base text-brand-muted">No se pudo mostrar este contenido. Recarga la página para intentarlo de nuevo; tus datos no se perdieron.</p>
      <Button variant="orange" className="min-h-12 px-6 text-base font-bold" onClick={onRecargar}>
        <RotateCw className="h-5 w-5" aria-hidden="true" /> Recargar
      </Button>
    </div>
  );
}

/**
 * Captura errores de render de sus hijos. Con `resetKey` (p. ej. la ruta) se recupera solo al cambiar de sección,
 * de modo que una pestaña rota no deja inutilizables las demás.
 */
export class ErrorBoundary extends Component {
  state = { error: null, resetKey: this.props.resetKey };

  static getDerivedStateFromError(error) {
    return { error };
  }

  static getDerivedStateFromProps(props, state) {
    if (props.resetKey !== state.resetKey) return { error: null, resetKey: props.resetKey };
    return null;
  }

  componentDidCatch(error, info) {
    // Deja rastro en la consola para diagnosticar; el usuario solo ve el mensaje amable.
    console.error("Error de render en la sección:", error, info?.componentStack);
  }

  render() {
    if (this.state.error) return <FallbackError onRecargar={() => window.location.reload()} />;
    return this.props.children;
  }
}
