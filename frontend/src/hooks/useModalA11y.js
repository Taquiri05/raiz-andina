import { useEffect, useRef } from "react";

const FOCALIZABLES =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Accesibilidad de un diálogo: foco inicial al abrirse, trampa de Tab, cierre con Escape y devolución del foco al cerrar.
 *
 * Importante: el efecto depende SOLO de `open`. `onClose` casi siempre llega como función nueva en cada render del padre
 * (`onClose={() => setX(null)}`); si fuera una dependencia, cada tecla escrita en un campo controlado reiniciaría el efecto,
 * volvería a enfocar el primer elemento (el botón X) y se perdería el foco del campo. Por eso se lee desde una referencia.
 */
export function useModalA11y({ open, onClose, dialogRef }) {
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return undefined;

    const anterior = document.activeElement;
    const dialogo = dialogRef.current;
    const focalizables = () => [...(dialogo?.querySelectorAll(FOCALIZABLES) || [])];

    const manejarTeclado = (evento) => {
      if (evento.key === "Escape") {
        evento.preventDefault();
        onCloseRef.current?.();
        return;
      }
      if (evento.key !== "Tab") return;
      const elementos = focalizables();
      const primero = elementos[0];
      const ultimo = elementos.at(-1);
      if (!primero || !ultimo) {
        evento.preventDefault();
        dialogo.focus();
      } else if (evento.shiftKey && document.activeElement === primero) {
        evento.preventDefault();
        ultimo.focus();
      } else if (!evento.shiftKey && document.activeElement === ultimo) {
        evento.preventDefault();
        primero.focus();
      }
    };

    document.addEventListener("keydown", manejarTeclado);
    // Foco inicial una sola vez por apertura: si ya hay foco dentro del diálogo, no se mueve.
    const temporizador = window.setTimeout(() => {
      if (dialogo && !dialogo.contains(document.activeElement)) (focalizables()[0] || dialogo).focus();
    }, 0);
    return () => {
      window.clearTimeout(temporizador);
      document.removeEventListener("keydown", manejarTeclado);
      anterior?.focus?.();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
}
