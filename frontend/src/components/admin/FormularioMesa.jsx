import { useState } from "react";
import { mesaService } from "@/services/mesaService";
import { getErrorMessage } from "@/services/api";
import { CAPACIDAD_MAXIMA_MESA, OPCIONES_OCASION, ocasionSugerida } from "@/utils/ocasionReserva";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { FormField } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";

const CAMPO = "min-h-12 text-base";

function validar({ numero, capacidad }) {
  const errores = {};
  const n = Number(numero);
  const c = Number(capacidad);
  if (!String(numero).trim()) errores.numero = "Escribe el número de la mesa.";
  else if (!Number.isInteger(n) || n < 1 || n > 999) errores.numero = "El número debe ser un entero entre 1 y 999.";
  if (!String(capacidad).trim()) errores.capacidad = "Indica cuántas personas caben.";
  else if (!Number.isInteger(c) || c < 1 || c > CAPACIDAD_MAXIMA_MESA) {
    errores.capacidad = `La capacidad debe estar entre 1 y ${CAPACIDAD_MAXIMA_MESA} personas.`;
  }
  return errores;
}

/**
 * Alta y edición de una mesa de la sede (modal). Los errores del servidor (número repetido, capacidad, mesa con reservas)
 * se muestran en español junto al campo que corresponde, o arriba si no es de un campo.
 */
export function FormularioMesa({ mesa, onCerrar, onGuardado }) {
  const editando = Boolean(mesa);
  const [valores, setValores] = useState({
    numero: mesa ? String(mesa.numero) : "",
    capacidad: mesa ? String(mesa.capacidad) : "4",
    tipo_ocasion: mesa?.tipo_ocasion || ocasionSugerida(4),
  });
  const [tipoTocado, setTipoTocado] = useState(editando);
  const [errores, setErrores] = useState({});
  const [errorGeneral, setErrorGeneral] = useState("");
  const [guardando, setGuardando] = useState(false);

  const cambiar = (campo) => (e) => {
    const valor = e.target.value;
    setValores((v) => {
      const siguiente = { ...v, [campo]: valor };
      // Al elegir la capacidad se sugiere el tipo de mesa, mientras la persona no lo haya elegido a mano.
      if (campo === "capacidad" && !tipoTocado && Number.isFinite(Number(valor))) siguiente.tipo_ocasion = ocasionSugerida(Number(valor));
      return siguiente;
    });
    setErrores((prev) => ({ ...prev, [campo]: undefined }));
  };

  const guardar = async (e) => {
    e.preventDefault();
    const encontrados = validar(valores);
    setErrores(encontrados);
    if (Object.keys(encontrados).length > 0) return;
    setGuardando(true);
    setErrorGeneral("");
    const datos = { numero: Number(valores.numero), capacidad: Number(valores.capacidad), tipo_ocasion: valores.tipo_ocasion };
    try {
      if (editando) await mesaService.actualizar(mesa.id, datos);
      else await mesaService.crear(datos);
      onGuardado(editando ? `Mesa ${datos.numero} actualizada.` : `Mesa ${datos.numero} agregada.`);
    } catch (err) {
      const campo = err?.response?.data?.campo;
      const mensaje = getErrorMessage(err);
      if (campo === "numero" || campo === "capacidad") setErrores({ [campo]: mensaje });
      else setErrorGeneral(mensaje);
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Modal open onClose={() => !guardando && onCerrar()} title={editando ? `Editar la mesa ${mesa.numero}` : "Agregar mesa"}>
      <form onSubmit={guardar} noValidate className="space-y-5 [&_input]:text-base [&_label]:text-base [&_select]:text-base" data-formulario-mesa>
        {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
        <FormField label="Número de la mesa" required error={errores.numero}>
          <Input type="number" inputMode="numeric" min={1} max={999} className={CAMPO} value={valores.numero} onChange={cambiar("numero")} error={errores.numero} />
        </FormField>
        <FormField label="Capacidad (personas)" required error={errores.capacidad}>
          <Input type="number" inputMode="numeric" min={1} max={CAPACIDAD_MAXIMA_MESA} className={CAMPO} value={valores.capacidad} onChange={cambiar("capacidad")} error={errores.capacidad} />
        </FormField>
        <p className="-mt-3 text-sm text-brand-muted">Máximo {CAPACIDAD_MAXIMA_MESA} personas por mesa.</p>
        <FormField label="Tipo de mesa" required>
          <Select
            className={CAMPO}
            value={valores.tipo_ocasion}
            onChange={(e) => {
              setTipoTocado(true);
              cambiar("tipo_ocasion")(e);
            }}
          >
            {OPCIONES_OCASION.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label} — {o.descripcion}
              </option>
            ))}
          </Select>
        </FormField>
        <div className="flex flex-col-reverse gap-3 border-t border-brand-line pt-5 sm:flex-row sm:justify-end">
          <Button type="button" variant="outline" className="min-h-12 border-2" disabled={guardando} onClick={onCerrar}>
            Cancelar
          </Button>
          <Button type="submit" variant="orange" className="min-h-12 px-8 text-base font-bold" disabled={guardando}>
            {guardando ? <Spinner size="sm" /> : editando ? "Guardar cambios" : "Agregar mesa"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
