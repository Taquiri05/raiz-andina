import { forwardRef, useEffect, useMemo, useRef } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Minus, Plus, CalendarCheck, CircleCheck, CircleX, Clock, GlassWater, Info, Phone, Search, User, Users } from "lucide-react";
import { formatearHora12, formatearHorario12 } from "@/utils/fechaHora";
import { generarFranjas, hoyLima } from "@/utils/franjasReserva";
import { MAX_PERSONAS_RESERVA, OPCIONES_OCASION, ocasionCompatible, ocasionSugerida } from "@/utils/ocasionReserva";
import { reservaRegistradoSchema, reservaSchema } from "@/schemas/reservaSchema";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { Select } from "@/components/ui/Select";
import { FormField } from "@/components/ui/Label";
import { Spinner } from "@/components/ui/Spinner";
import { Card, CardContent } from "@/components/ui/Card";
import { SelectorHora } from "@/components/reservas/SelectorHora";

// Campos más altos y de 16 px; las etiquetas se leen sin esfuerzo.
const CAMPO = "min-h-12 text-base";
const BOTON_CANTIDAD =
  "flex h-12 w-12 shrink-0 items-center justify-center rounded-[10px] border-2 border-brand-field bg-brand-surface text-brand-ink transition-colors hover:border-brand-brick hover:bg-brand-cream focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold disabled:cursor-not-allowed disabled:opacity-50";

function EtiquetaReserva({ icono: Icono, children }) {
  return <span className="reservas-etiqueta-campo"><Icono aria-hidden="true" /> {children}</span>;
}

/** Número de personas con − / + visibles. Sigue siendo un `input` numérico (escribir también funciona). */
const CampoPersonas = forwardRef(({ onMenos, onMas, valor, ...props }, ref) => (
  <div className="reservas-personas flex items-center gap-2">
    <button type="button" className={BOTON_CANTIDAD} onClick={onMenos} disabled={!(valor > 1)} aria-label="Quitar una persona">
      <Minus className="h-5 w-5" aria-hidden="true" />
    </button>
    <Input ref={ref} type="number" inputMode="numeric" min={1} max={MAX_PERSONAS_RESERVA} className={CAMPO + " text-center font-bold"} {...props} />
    <button type="button" className={BOTON_CANTIDAD} onClick={onMas} disabled={valor >= MAX_PERSONAS_RESERVA} aria-label="Agregar una persona">
      <Plus className="h-5 w-5" aria-hidden="true" />
    </button>
  </div>
));
CampoPersonas.displayName = "CampoPersonas";

export function FormularioReserva({
  onSubmit,
  loading,
  consultando,
  disponibilidad,
  onConsultar,
  sesionCliente = false,
  valoresIniciales = {},
  sinMesas = false,
  onListaEspera,
  anotando = false,
  sede = null,
  contextoSede,
  aviso,
}) {
  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(sesionCliente ? reservaRegistradoSchema : reservaSchema),
    defaultValues: {
      num_personas: 2,
      tipo_ocasion: ocasionSugerida(valoresIniciales.num_personas ?? 2),
      ...valoresIniciales,
    },
  });

  const fecha = watch("fecha");
  const hora = watch("hora");
  const tipo_ocasion = watch("tipo_ocasion");
  const num_personas = watch("num_personas");
  const hoy = hoyLima();

  // Franjas válidas: horario de la sede, pasos de 30 min y, hoy, al menos 60 min de anticipación (HU-36 CA4).
  const franjas = useMemo(
    () => generarFranjas({ apertura: sede?.hora_apertura, cierre: sede?.hora_cierre, fecha }),
    [sede?.hora_apertura, sede?.hora_cierre, fecha]
  );
  const horarioSede = formatearHorario12(sede?.hora_apertura, sede?.hora_cierre);

  // Si la fecha cambia y la hora elegida ya no es válida (p. ej. hoy y ya pasó), se limpia para elegir otra.
  useEffect(() => {
    if (hora && franjas.length > 0 && !franjas.includes(hora)) setValue("hora", "", { shouldValidate: false });
  }, [franjas, hora, setValue]);

  // Al cambiar el número de personas el tipo se preselecciona solo; el valor inicial (lista de espera) se respeta.
  const personasPrevias = useRef(num_personas);
  useEffect(() => {
    if (personasPrevias.current === num_personas) return;
    personasPrevias.current = num_personas;
    if (Number.isFinite(num_personas)) setValue("tipo_ocasion", ocasionSugerida(num_personas));
  }, [num_personas, setValue]);

  const opcionElegida = OPCIONES_OCASION.find((o) => o.value === tipo_ocasion);
  const ocasionIncoherente = opcionElegida && Number.isFinite(num_personas) && !ocasionCompatible(opcionElegida, num_personas);
  const excedePersonas = Number.isFinite(num_personas) && num_personas > MAX_PERSONAS_RESERVA;

  const cambiarPersonas = (delta) => {
    const actual = Number.isFinite(num_personas) ? num_personas : 1;
    setValue("num_personas", Math.min(MAX_PERSONAS_RESERVA, Math.max(1, actual + delta)), { shouldValidate: true });
  };

  // HU-38: sin mesas (lo dijo la consulta o el servidor al reservar) se ofrece la lista de espera.
  const ofreceListaEspera = Boolean(onListaEspera) && (sinMesas || disponibilidad?.disponible === false);

  const handleConsultar = () => {
    if (fecha && tipo_ocasion && num_personas) {
      onConsultar?.({ fecha, hora, tipo_ocasion, num_personas });
    }
  };

  const registroPersonas = register("num_personas", { valueAsNumber: true });

  return (
    <Card className="reservas-panel">
      <CardContent className="reservas-panel-contenido">
        <header className="reservas-panel-titulo">
          <CalendarCheck aria-hidden="true" />
          <div>
            <h2>Datos de la reserva</h2>
            <p>Completa el formulario y te asignaremos la mesa ideal automáticamente.</p>
          </div>
        </header>
        {contextoSede}
        {aviso}
        <form
          onSubmit={handleSubmit(onSubmit)}
          className="reservas-formulario"
          noValidate
        >
          <div className="reservas-campos">
            {sesionCliente && (
              <p className="reservas-campo-completo text-brand-ink">
                Usaremos el nombre y el teléfono de tu cuenta. Puedes cambiarlos solo para esta reserva.
              </p>
            )}
            <FormField label={<EtiquetaReserva icono={User}>Nombre completo</EtiquetaReserva>} required={!sesionCliente} error={errors.cliente_nombre?.message}>
              <Input {...register("cliente_nombre")} className={CAMPO} placeholder="Ej: Juan Pérez" autoComplete="name" error={errors.cliente_nombre} />
            </FormField>

            <FormField label={<EtiquetaReserva icono={Phone}>Teléfono de contacto</EtiquetaReserva>} required={!sesionCliente} error={errors.cliente_contacto?.message}>
              <InputCelular {...register("cliente_contacto")} className={CAMPO} error={errors.cliente_contacto} />
            </FormField>

            <FormField label={<EtiquetaReserva icono={CalendarCheck}>Fecha</EtiquetaReserva>} required error={errors.fecha?.message}>
              <Input type="date" min={hoy} {...register("fecha")} className={CAMPO} error={errors.fecha} />
            </FormField>

            <div>
              <FormField label={<EtiquetaReserva icono={Users}>Número de personas</EtiquetaReserva>} required error={errors.num_personas?.message}>
                <CampoPersonas
                  valor={num_personas}
                  onMenos={() => cambiarPersonas(-1)}
                  onMas={() => cambiarPersonas(1)}
                  {...registroPersonas}
                  error={errors.num_personas}
                />
              </FormField>
              {excedePersonas && (
                <p className="mt-1.5 text-sm font-medium text-brand-error">
                  Máximo {MAX_PERSONAS_RESERVA} personas por reserva. Para grupos más grandes, comunícate con la sede.
                </p>
              )}
            </div>

            <div className={fecha && franjas.length ? "reservas-campo-completo" : undefined}>
              <FormField label={<EtiquetaReserva icono={Clock}>Hora</EtiquetaReserva>} required error={errors.hora?.message}>
                <SelectorHora
                  franjas={fecha ? franjas : []}
                  valor={hora}
                  onChange={(valor) => setValue("hora", valor, { shouldValidate: true })}
                  vacio={
                    !fecha
                      ? "Elige primero la fecha para ver las horas disponibles."
                      : "Ya no quedan horas disponibles para esa fecha. Prueba con otro día."
                  }
                />
              </FormField>
              <input type="hidden" {...register("hora")} />
              {formatearHora12(hora) && (
                <p className="mt-1 text-base font-semibold text-brand-ink" data-hora-12>Hora elegida: {formatearHora12(hora)}</p>
              )}
            </div>

            <div className={fecha && franjas.length ? "reservas-campo-completo" : undefined}>
              <FormField label={<EtiquetaReserva icono={GlassWater}>Tipo de ocasión</EtiquetaReserva>} required error={errors.tipo_ocasion?.message}>
                <Select {...register("tipo_ocasion")} className={CAMPO} error={errors.tipo_ocasion}>
                  {OPCIONES_OCASION.map((o) => {
                    const compatible = ocasionCompatible(o, num_personas);
                    return (
                      <option key={o.value} value={o.value} disabled={!compatible && o.value !== tipo_ocasion}>
                        {o.label}
                        {!compatible ? ` (${o.nota})` : ""}
                      </option>
                    );
                  })}
                </Select>
              </FormField>
              <p className={"mt-1.5 text-sm " + (ocasionIncoherente ? "font-semibold text-brand-error" : "text-brand-muted")}>
                {ocasionIncoherente
                  ? `Este tipo no es para ${num_personas} ${num_personas === 1 ? "persona" : "personas"}: ${opcionElegida.nota.toLowerCase()}.`
                  : opcionElegida?.descripcion ?? "Se elige según el número de personas."}
              </p>
            </div>
          </div>

          <div className="reservas-horario">
            <Info aria-hidden="true" />
            <p>
              {horarioSede && <strong>Horario de atención: {horarioSede}. </strong>}
              Reserva con al menos 1 hora de anticipación; las horas van de 30 en 30 minutos.
            </p>
          </div>

          {disponibilidad && (
            <div
              role="status"
              aria-live="polite"
              className={`flex gap-3 rounded-xl border-2 p-4 text-base ${
                disponibilidad.disponible
                  ? "border-brand-success bg-brand-surface text-brand-ink"
                  : "border-brand-error bg-brand-surface text-brand-ink"
              }`}
            >
              {disponibilidad.disponible ? (
                <CircleCheck className="mt-0.5 h-6 w-6 shrink-0 text-brand-success" aria-hidden="true" />
              ) : (
                <CircleX className="mt-0.5 h-6 w-6 shrink-0 text-brand-error" aria-hidden="true" />
              )}
              <div className="min-w-0">
                {disponibilidad.disponible ? (
                  <>
                    <p className="font-bold">Hay mesas disponibles para tu reserva.</p>
                    {disponibilidad.horarios_sugeridos?.length > 0 && (
                      <>
                        <p className="mt-1 text-sm text-brand-muted">También hay lugar a estas horas:</p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {disponibilidad.horarios_sugeridos.map((h) => (
                            <span key={h} className="rounded-full border border-brand-line bg-brand-cream px-3 py-1 text-sm font-bold tabular-nums">
                              {formatearHora12(h) || h}
                            </span>
                          ))}
                        </div>
                      </>
                    )}
                  </>
                ) : (
                  <p className="font-bold">No hay mesas disponibles para el horario seleccionado. Prueba otra fecha u hora.</p>
                )}
              </div>
            </div>
          )}

          {ofreceListaEspera && (
            <div className="rounded-xl border border-brand-line bg-brand-cream p-4 text-base text-brand-ink" data-lista-espera-oferta>
              <p className="mb-3">
                ¿Te avisamos si se libera una mesa? Te anotamos con los datos de arriba y verás tu lugar en la lista.
              </p>
              <Button
                type="button"
                variant="outline"
                className="min-h-12 w-full border-2 sm:w-auto"
                disabled={anotando}
                onClick={handleSubmit(onListaEspera)}
              >
                {anotando ? <Spinner size="sm" label="Anotándote en la lista" /> : "Anotarme en lista de espera"}
              </Button>
            </div>
          )}

          <div className="reservas-acciones">
            <Button
              type="button"
              variant="outline"
              className="min-h-12 w-full border-2 sm:w-auto"
              onClick={handleConsultar}
              disabled={consultando}
            >
              {consultando ? <Spinner size="sm" label="Consultando disponibilidad" /> : <><Search aria-hidden="true" /> Consultar disponibilidad</>}
            </Button>
            <Button type="submit" variant="orange" className="min-h-12 w-full px-8 text-base font-extrabold sm:w-auto" disabled={loading}>
              {loading ? <Spinner size="sm" label="Guardando reserva" /> : <><CalendarCheck className="h-5 w-5" aria-hidden="true" /> Confirmar reserva</>}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
