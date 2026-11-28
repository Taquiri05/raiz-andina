import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Check, Eye, EyeOff, Minus } from "lucide-react";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { Select } from "@/components/ui/Select";
import { FormError, FormField, Label } from "@/components/ui/Label";
import { Alert, Spinner } from "@/components/ui/Spinner";
import { cuentaEdicionSchema, cuentaSchema } from "@/schemas/cuentaSchema";
import { getErrorMessage } from "@/services/api";
import {
  ETIQUETAS_ROL, ROLES_PERSONAL, avisoDelServidor, etiquetaRol, reglasPassword, valoresFormularioCuenta,
} from "@/utils/cuentas";

/**
 * Estado común de las confirmaciones: ejecuta la acción, muestra el aviso del servidor (trabajo en curso, error) y, si el
 * servidor pide confirmar que la sede quedará sin administrador, cambia a una segunda confirmación explícita.
 */
function useAccionConfirmada(ejecutar, { avisoInicial = null, extraInicial = false } = {}) {
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState(avisoInicial);
  const [extra, setExtra] = useState(extraInicial);

  const confirmar = async (...args) => {
    setEnviando(true);
    setError(null);
    try {
      await ejecutar(...args, extra);
    } catch (err) {
      const aviso = avisoDelServidor(err);
      if (aviso.requiereConfirmacion) {
        setExtra(true);
        setError(aviso.mensaje);
      } else {
        setError(getErrorMessage(err));
      }
    } finally {
      setEnviando(false);
    }
  };
  return { enviando, error, extra, confirmar };
}

function AvisoSedeSinAdmin({ mensaje }) {
  return (
    <Alert variant="warning" data-aviso-sin-admin>
      <p className="font-bold">La sede quedaría sin administrador.</p>
      <p>{mensaje}</p>
    </Alert>
  );
}

function PieAccion({ enviando, extra, textoNormal, textoExtra, variante = "orange", onCancelar, deshabilitado = false }) {
  return (
    <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <Button type="button" variant="outline" className="text-base" onClick={onCancelar} disabled={enviando}>Cancelar</Button>
      <Button type="submit" variant={extra ? "destructive" : variante} className="text-base" disabled={enviando || deshabilitado}>
        {enviando ? <Spinner size="sm" /> : extra ? textoExtra : textoNormal}
      </Button>
    </div>
  );
}

function ErrorAccion({ error, extra }) {
  if (!error) return null;
  return extra ? <AvisoSedeSinAdmin mensaje={error} /> : <Alert variant="error">{error}</Alert>;
}

/** Cambiar de sede: solo sedes activas, y una confirmación que avisa que se cerrará la sesión de la cuenta. */
export function ModalCambiarSede({ cuenta, sedesActivas, onConfirmar, onCancelar, avisoInicial = null, extraInicial = false }) {
  const otras = sedesActivas.filter((s) => s.id !== cuenta.sede_id);
  const [sedeId, setSedeId] = useState(otras[0]?.id ?? "");
  const accion = useAccionConfirmada((id, extra) => onConfirmar(Number(id), extra), { avisoInicial, extraInicial });
  const destino = otras.find((s) => String(s.id) === String(sedeId));

  return (
    <Modal open onClose={onCancelar} title="Cambiar de sede">
      <form onSubmit={(e) => { e.preventDefault(); accion.confirmar(sedeId); }} className="space-y-4" data-modal-sede>
        <p className="text-base text-brand-ink">
          <strong>{cuenta.nombre}</strong> · {etiquetaRol(cuenta.rol)}
        </p>
        {otras.length === 0 ? (
          <Alert variant="info">No hay otra sede activa a la que mover esta cuenta.</Alert>
        ) : (
          <FormField label="Nueva sede" required>
            <Select name="nueva_sede" className="text-base" value={sedeId} onChange={(e) => setSedeId(e.target.value)} disabled={accion.enviando}>
              {otras.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
            </Select>
          </FormField>
        )}
        <Alert variant="info" data-aviso-sesion>
          Al cambiar de sede se <strong>cerrará la sesión</strong> de {cuenta.nombre} en todos sus dispositivos. Tendrá que iniciar
          sesión otra vez para trabajar en {destino ? destino.nombre : "la nueva sede"}.
        </Alert>
        <ErrorAccion error={accion.error} extra={accion.extra} />
        <PieAccion
          enviando={accion.enviando} extra={accion.extra} onCancelar={onCancelar} deshabilitado={otras.length === 0}
          textoNormal="Cambiar de sede y cerrar su sesión" textoExtra="Cambiar de todos modos"
        />
      </form>
    </Modal>
  );
}

/** Desactivar (explica que no podrá iniciar sesión) o activar una cuenta. */
export function ModalEstadoCuenta({ cuenta, activar, onConfirmar, onCancelar, avisoInicial = null, extraInicial = false }) {
  const accion = useAccionConfirmada((extra) => onConfirmar(extra), { avisoInicial, extraInicial });
  return (
    <Modal open onClose={onCancelar} title={activar ? "Activar cuenta" : "Desactivar cuenta"}>
      <form onSubmit={(e) => { e.preventDefault(); accion.confirmar(); }} className="space-y-4" data-modal-estado>
        <p className="text-base text-brand-ink">
          <strong>{cuenta.nombre}</strong> ({cuenta.email})
        </p>
        {activar ? (
          <p className="text-base text-brand-ink">La cuenta volverá a poder iniciar sesión con su contraseña actual.</p>
        ) : (
          <Alert variant="warning">
            <strong>{cuenta.nombre} no podrá iniciar sesión</strong> mientras la cuenta esté inactiva, y se cerrará su sesión actual.
            Podrás activarla de nuevo cuando quieras.
          </Alert>
        )}
        <ErrorAccion error={accion.error} extra={accion.extra} />
        <PieAccion
          enviando={accion.enviando} extra={accion.extra} onCancelar={onCancelar} variante={activar ? "orange" : "destructive"}
          textoNormal={activar ? "Activar cuenta" : "Desactivar cuenta"} textoExtra="Desactivar de todos modos"
        />
      </form>
    </Modal>
  );
}

/** Restablecer contraseña: se envía el enlace al correo de la cuenta; nunca se muestra una contraseña. */
export function ModalRestablecer({ cuenta, onConfirmar, onCancelar, avisoInicial = null }) {
  const accion = useAccionConfirmada(() => onConfirmar(), { avisoInicial });
  return (
    <Modal open onClose={onCancelar} title="Restablecer contraseña">
      <form onSubmit={(e) => { e.preventDefault(); accion.confirmar(); }} className="space-y-4" data-modal-restablecer>
        <p className="text-base text-brand-ink">
          Se enviará a <strong>{cuenta.email}</strong> un enlace para que {cuenta.nombre} elija una nueva contraseña. La contraseña
          actual sigue valiendo hasta que use el enlace, y el enlace vence a los 30 minutos.
        </p>
        <ErrorAccion error={accion.error} extra={false} />
        <PieAccion enviando={accion.enviando} extra={false} onCancelar={onCancelar} textoNormal="Enviar enlace" />
      </form>
    </Modal>
  );
}

function ReglasPassword({ valor, id }) {
  return (
    <ul id={id} className="mt-2 space-y-1 text-base" aria-label="Reglas de la contraseña">
      {reglasPassword(valor).map((regla) => (
        <li key={regla.id} className={"flex items-center gap-2 " + (regla.cumple ? "text-brand-success" : "text-brand-muted")}>
          {regla.cumple ? <Check className="h-4 w-4" aria-hidden="true" /> : <Minus className="h-4 w-4" aria-hidden="true" />}
          <span>{regla.texto}</span>
          <span className="sr-only">{regla.cumple ? "(cumple)" : "(pendiente)"}</span>
        </li>
      ))}
    </ul>
  );
}

/** Nueva cuenta y Editar: errores por campo en español; el rol no se cambia al editar. */
export function ModalFormularioCuenta({ modo, cuenta, sedesActivas, onGuardar, onCancelar }) {
  const editar = modo === "editar";
  const form = useForm({
    resolver: zodResolver(editar ? cuentaEdicionSchema : cuentaSchema),
    defaultValues: valoresFormularioCuenta(modo, cuenta, sedesActivas),
  });
  const [enviando, setEnviando] = useState(false);
  const [errorGeneral, setErrorGeneral] = useState("");
  const [verPassword, setVerPassword] = useState(false);
  const errores = form.formState.errors;
  const password = form.watch("password") || "";

  const enviar = async (datos) => {
    setEnviando(true);
    setErrorGeneral("");
    const { telefono, ...resto } = datos;
    const carga = editar ? { ...resto, telefono: telefono || null } : { ...resto, ...(telefono ? { telefono } : {}) };
    try {
      await onGuardar(carga);
    } catch (err) {
      const aviso = avisoDelServidor(err);
      const campos = editar ? ["email", "telefono"] : ["email", "sede_id", "telefono"];
      if (aviso.campo && campos.includes(aviso.campo) && aviso.mensaje) form.setError(aviso.campo, { message: aviso.mensaje });
      else setErrorGeneral(getErrorMessage(err));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <Modal open onClose={onCancelar} title={editar ? "Editar cuenta" : "Nueva cuenta"}>
      <form onSubmit={form.handleSubmit(enviar)} className="space-y-4" noValidate data-formulario-cuenta>
        <FormField label="Nombre" required error={errores.nombre?.message}>
          <Input className="text-base" autoComplete="off" {...form.register("nombre")} />
        </FormField>
        <FormField label="Correo electrónico" required error={errores.email?.message}>
          <Input className="text-base" type="email" autoComplete="off" {...form.register("email")} />
        </FormField>
        <FormField label="Teléfono (opcional)" error={errores.telefono?.message}>
          <InputCelular className="text-base" {...form.register("telefono")} error={errores.telefono} />
        </FormField>
        {editar ? (
          <p className="text-base text-brand-ink">
            <span className="font-bold">Rol:</span> {etiquetaRol(cuenta.rol)} <span className="text-brand-muted">(no se puede cambiar)</span>
          </p>
        ) : (
          <>
            <FormField label="Rol" required error={errores.rol?.message}>
              <Select className="text-base" {...form.register("rol")}>
                {ROLES_PERSONAL.map((rol) => <option key={rol} value={rol}>{ETIQUETAS_ROL[rol]}</option>)}
              </Select>
            </FormField>
            <FormField label="Sede" required error={errores.sede_id?.message}>
              <Select className="text-base" {...form.register("sede_id")}>
                {sedesActivas.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
              </Select>
            </FormField>
            <div>
              <Label htmlFor="cuenta-password" required>Contraseña</Label>
              <div className="relative">
                <Input
                  id="cuenta-password"
                  className="pr-14 text-base"
                  type={verPassword ? "text" : "password"}
                  autoComplete="new-password"
                  aria-required="true"
                  aria-invalid={errores.password ? true : undefined}
                  aria-describedby={errores.password ? "cuenta-password-error cuenta-password-reglas" : "cuenta-password-reglas"}
                  error={errores.password}
                  {...form.register("password")}
                />
                <button
                  type="button"
                  onClick={() => setVerPassword((v) => !v)}
                  aria-label={verPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                  aria-controls="cuenta-password"
                  className="absolute inset-y-0 right-0 flex min-w-11 items-center justify-center rounded-r-[10px] text-brand-muted hover:text-brand-ink focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent"
                >
                  {verPassword ? <EyeOff className="h-5 w-5" aria-hidden="true" /> : <Eye className="h-5 w-5" aria-hidden="true" />}
                </button>
              </div>
              <FormError id="cuenta-password-error" message={errores.password?.message} />
              <ReglasPassword id="cuenta-password-reglas" valor={password} />
            </div>
          </>
        )}
        {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <Button type="button" variant="outline" className="text-base" onClick={onCancelar} disabled={enviando}>Cancelar</Button>
          <Button type="submit" variant="orange" className="text-base" disabled={enviando || (!editar && sedesActivas.length === 0)}>
            {enviando ? <Spinner size="sm" /> : editar ? "Guardar cambios" : "Crear cuenta"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
