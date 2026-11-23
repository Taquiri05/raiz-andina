import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button } from "@/components/ui/Button";

async function copiarAlPortapapeles(texto) {
  try {
    await navigator.clipboard.writeText(texto);
    return true;
  } catch {
    try {
      const auxiliar = document.createElement("textarea");
      auxiliar.value = texto;
      auxiliar.setAttribute("readonly", "");
      auxiliar.style.position = "fixed";
      auxiliar.style.opacity = "0";
      document.body.appendChild(auxiliar);
      auxiliar.select();
      const ok = document.execCommand("copy");
      auxiliar.remove();
      return ok;
    } catch {
      return false;
    }
  }
}

/** Botón «Copiar código»: copia el código del pedido y confirma con un mensaje anunciado a lectores de pantalla. */
export function BotonCopiarCodigo({ codigo, className }) {
  const [estado, setEstado] = useState("reposo");

  const copiar = async () => {
    const ok = await copiarAlPortapapeles(codigo);
    setEstado(ok ? "copiado" : "error");
    window.setTimeout(() => setEstado("reposo"), 2500);
  };

  return (
    <>
      <Button type="button" variant="outline" onClick={copiar} className={`min-h-12 border-2 border-brand-accent text-base font-bold text-brand-brick ${className ?? ""}`} data-copiar-codigo>
        {estado === "copiado" ? <Check className="h-5 w-5" aria-hidden="true" /> : <Copy className="h-5 w-5" aria-hidden="true" />}
        {estado === "copiado" ? "Código copiado" : "Copiar código"}
      </Button>
      <span role="status" aria-live="polite" className="sr-only">
        {estado === "copiado" ? "Código copiado al portapapeles" : estado === "error" ? "No se pudo copiar; selecciónalo a mano" : ""}
      </span>
    </>
  );
}
