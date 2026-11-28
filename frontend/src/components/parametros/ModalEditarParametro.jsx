import { useEffect, useRef, useState } from "react";
import { ArrowRight, RotateCcw } from "lucide-react";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { FormError, Label } from "@/components/ui/Label";
import { getErrorMessage } from "@/services/api";
import {
  esMismoValor, rangoParametro, resumenCambio, sufijoParametro, validarValorParametro, valorDefectoParaCampo, valorParaEnviar,
  formatearValorParametro,
} from "@/utils/parametros";

/**
 * Edición de un parámetro: nombre, descripción, campo con la unidad como sufijo, rango permitido y valor por defecto.
 * «Guardar» primero muestra «Antes → Después» y recién «Confirmar y aplicar» llama al servidor.
 * `onGuardar(valor)` devuelve una promesa; si el servidor rechaza el valor (422) el mensaje aparece en el campo.
 */
export function ModalEditarParametro({ parametro, onGuardar, onCancelar, valorInicial, pasoInicial = "editar", errorInicial = "" }) {
  const [texto, setTexto] = useState(valorInicial ?? String(parametro.valor));
  const [error, setError] = useState(errorInicial);
  const [paso, setPaso] = useState(pasoInicial); // "editar" | "confirmar"
  const [enviando, setEnviando] = useState(false);
  const [errorGeneral, setErrorGeneral] = useState("");
  const botonConfirmar = useRef(null);
  const campo = useRef(null);
  const sufijo = sufijoParametro(parametro);
  const rango = rangoParametro(parametro);
  const defecto = valorDefectoParaCampo(parametro);
  const esTexto = parametro.tipo === "texto";

  useEffect(() => {
    if (paso === "confirmar") botonConfirmar.current?.focus();
    else campo.current?.focus();
  }, [paso]);

  const revisar = (evento) => {
    evento.preventDefault();
    const mensaje = validarValorParametro(parametro, texto) || (esMismoValor(parametro, texto) ? "Es el mismo valor que ya tiene. Escribe uno distinto o cancela." : "");
    setError(mensaje);
    if (!mensaje) setPaso("confirmar");
    else campo.current?.focus();
  };

  const aplicar = async () => {
    setEnviando(true);
    setErrorGeneral("");
    try {
      await onGuardar(valorParaEnviar(texto));
    } catch (err) {
      if (err?.response?.data?.campo === "valor" || err?.response?.status === 422) {
        setError(getErrorMessage(err));
        setPaso("editar");
      } else {
        setErrorGeneral(getErrorMessage(err));
      }
    } finally {
      setEnviando(false);
    }
  };

  const cambio = paso === "confirmar" ? resumenCambio(parametro, texto) : null;
  const idError = "parametro-valor-error";
  const idAyuda = "parametro-valor-ayuda";

  return (
    <Modal open onClose={() => { if (!enviando) onCancelar(); }} title="Editar parámetro">
      <div className="space-y-4" data-modal-parametro>
        <div className="parametros-modal-contexto">
          <p className="text-lg font-bold text-brand-ink">{parametro.nombre}</p>
          <p className="mt-1 text-base text-brand-muted">{parametro.descripcion}</p>
        </div>

        {paso === "editar" ? (
          <form onSubmit={revisar} className="space-y-4" noValidate>
            <div>
              <Label htmlFor="parametro-valor">Valor</Label>
              <div className="parametros-modal-valor flex items-stretch gap-2">
                <Input
                  ref={campo}
                  id="parametro-valor"
                  name="valor"
                  className="text-base"
                  inputMode={esTexto ? "text" : "decimal"}
                  autoComplete="off"
                  maxLength={100}
                  value={texto}
                  error={Boolean(error)}
                  aria-invalid={error ? true : undefined}
                  aria-describedby={[idAyuda, error ? idError : null].filter(Boolean).join(" ")}
                  onChange={(e) => { setTexto(e.target.value); if (error) setError(""); }}
                />
                {sufijo && <span className="flex min-w-20 items-center rounded-[10px] bg-brand-cream px-3 text-base font-semibold text-brand-ink" data-sufijo>{sufijo}</span>}
              </div>
              <FormError id={idError} message={error} />
              <div id={idAyuda} className="parametros-modal-ayuda mt-2 space-y-1 text-base text-brand-muted">
                {rango && <p data-rango>Rango permitido: {rango}</p>}
                {defecto && <p data-defecto>Valor por defecto: {formatearValorParametro(parametro, defecto)}</p>}
              </div>
            </div>
            {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
            <div className="parametros-modal-pie">
              {defecto ? (
                <Button type="button" variant="outline" className="parametros-secundario text-base" onClick={() => { setTexto(defecto); setError(""); campo.current?.focus(); }}>
                  <RotateCcw className="h-4 w-4" aria-hidden="true" /> Restablecer valor por defecto
                </Button>
              ) : null}
              <div className="parametros-modal-acciones">
                <Button type="button" variant="outline" className="parametros-secundario text-base" onClick={onCancelar}>Cancelar</Button>
                <Button type="submit" variant="orange" className="parametros-primario text-base">Guardar</Button>
              </div>
            </div>
          </form>
        ) : (
          <div className="space-y-4" data-confirmacion-parametro>
            <Alert variant="warning">
              <p className="font-bold">Confirma el cambio</p>
              <p data-cambio className="mt-1 flex flex-wrap items-center gap-2 text-lg">
                <span>Antes: <strong>{cambio.antes}</strong></span>
                <ArrowRight className="h-5 w-5" aria-hidden="true" />
                <span>Después: <strong>{cambio.despues}</strong></span>
              </p>
              <p className="mt-1">Se aplicará en la siguiente operación, sin reiniciar el sistema.</p>
            </Alert>
            {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
            <div className="parametros-modal-acciones">
              <Button type="button" variant="outline" className="parametros-secundario text-base" onClick={() => setPaso("editar")} disabled={enviando}>Volver</Button>
              <Button ref={botonConfirmar} type="button" variant="orange" className="parametros-primario text-base" onClick={aplicar} disabled={enviando}>
                {enviando ? <><Spinner size="sm" /> Aplicando…</> : "Confirmar y aplicar"}
              </Button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
