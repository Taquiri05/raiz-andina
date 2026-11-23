import { formatearHorario12 } from "@/utils/fechaHora";
import { filasResumen, unirConfirmacion } from "@/utils/resumenReserva";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { CheckCircle, Clock, MapPin } from "lucide-react";
import { BotonCopiarCodigo } from "@/components/pedido/BotonCopiarCodigo";
import { FilasReserva } from "@/components/reservas/FilasReserva";
import { sedeService } from "@/services/sedeService";
import { reservaService } from "@/services/reservaService";
import { listaEsperaService } from "@/services/listaEsperaService";
import { guardarTokenListaEspera } from "@/services/listaEsperaTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useAuthStore } from "@/store/authStore";
import { guardarTokenReserva } from "@/services/reservaTokenStorage";
import { FormularioReserva } from "@/components/reservas/FormularioReserva";
import { Alert, EmptyState } from "@/components/ui/Spinner";
import { Card, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";

export default function ReservasPage() {
  const { sedeId, sede, elegirSede } = useSedeStore();
  const sesionCliente = useAuthStore((e) => e.isAuthenticated && e.usuario?.rol === "CLIENTE");
  const [loading, setLoading] = useState(false);
  const [consultando, setConsultando] = useState(false);
  const [error, setError] = useState("");
  const [disponibilidad, setDisponibilidad] = useState(null);
  const [confirmacion, setConfirmacion] = useState(null);
  const [sinMesas, setSinMesas] = useState(false);
  const [anotando, setAnotando] = useState(false);
  const navigate = useNavigate();
  // La sede guardada puede venir de una visita anterior sin dirección ni horario: se refresca desde la API pública.
  useEffect(() => {
    if (!sedeId || (sede?.hora_apertura && sede?.hora_cierre)) return;
    sedeService
      .listar()
      .then((sedes) => {
        const actual = sedes.find((x) => x.id === sedeId);
        if (actual) elegirSede(actual);
      })
      .catch(() => {});
  }, [sedeId, sede?.hora_apertura, sede?.hora_cierre, elegirSede]);
  // "Reservar ahora" desde la lista de espera llega con los datos precargados.
  const [params] = useSearchParams();
  const valoresIniciales = useMemo(() => {
    const v = {};
    if (params.get("fecha")) v.fecha = params.get("fecha");
    if (params.get("hora")) v.hora = params.get("hora");
    if (params.get("personas")) v.num_personas = Number(params.get("personas"));
    if (params.get("ocasion")) v.tipo_ocasion = params.get("ocasion");
    return v;
  }, [params]);

  const handleConsultar = async (params) => {
    if (!sedeId) return;
    setConsultando(true);
    setError("");
    try {
      const result = await reservaService.getDisponibilidad({ ...params, sede_id: sedeId });
      setDisponibilidad(result);
    } catch (err) {
      setError(getErrorMessage(err));
      setDisponibilidad(null);
    } finally {
      setConsultando(false);
    }
  };

  const handleSubmit = async (data) => {
    if (!sedeId) return;
    setLoading(true);
    setError("");
    setSinMesas(false);
    try {
      // Un cliente con sesión puede dejar nombre y teléfono en blanco: el servidor usa los de su cuenta.
      const cuerpo = Object.fromEntries(Object.entries({ ...data, sede_id: sedeId }).filter(([, v]) => v !== ""));
      const result = await reservaService.crear(cuerpo);
      // El token del invitado se entrega una sola vez: queda en este dispositivo.
      guardarTokenReserva(result.codigo_confirmacion, result.token_seguimiento);
      // La respuesta no trae personas ni tipo de mesa: se completan con lo enviado en el formulario.
      setConfirmacion(unirConfirmacion(result, data));
    } catch (err) {
      // El servidor avisa cuando no hay mesa y la lista de espera es posible (HU-38).
      if (err?.response?.status === 409 && err.response.data?.detalles?.some((d) => d.lista_espera_disponible)) {
        setSinMesas(true);
      }
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleListaEspera = async (data) => {
    if (!sedeId) return;
    setAnotando(true);
    setError("");
    try {
      const cuerpo = Object.fromEntries(Object.entries({ ...data, sede_id: sedeId }).filter(([, v]) => v !== ""));
      const entrada = await listaEsperaService.inscribir(cuerpo);
      // El token del invitado se entrega una sola vez: queda en este dispositivo.
      guardarTokenListaEspera(entrada.id, entrada.token_seguimiento);
      navigate("/reservas/lista-espera/" + entrada.id);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAnotando(false);
    }
  };

  if (confirmacion) {
    const filas = filasResumen({ reserva: confirmacion, sede, sedeId });
    const boton = "inline-flex min-h-12 w-full items-center justify-center rounded-lg px-5 text-base font-bold transition focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:w-auto";
    return (
      <div className="page-container mx-auto max-w-2xl">
        <Card className="shadow-elevated">
          <CardContent className="space-y-6 p-6 sm:p-10">
            <div className="text-center">
              <span className="mx-auto mb-4 flex h-20 w-20 items-center justify-center rounded-full bg-brand-cream">
                <CheckCircle className="h-12 w-12 text-brand-success" aria-hidden="true" />
              </span>
              <h2 className="font-display text-3xl font-extrabold text-brand-ink">¡Reserva confirmada!</h2>
              <p className="mt-2 text-base text-brand-ink">Tu mesa ha sido asignada. Guarda tu código de confirmación.</p>
            </div>

            <div className="rounded-xl border-2 border-brand-line bg-brand-cream p-5 text-center">
              <p className="text-sm font-semibold uppercase tracking-wide text-brand-muted">Código de confirmación</p>
              <p className="my-2 font-mono text-4xl font-bold tracking-widest text-brand-orange sm:text-5xl" data-codigo-reserva>
                {confirmacion.codigo_confirmacion}
              </p>
              <BotonCopiarCodigo codigo={confirmacion.codigo_confirmacion} className="w-full sm:w-auto" />
            </div>

            <FilasReserva filas={filas} />

            <p className="text-center text-base text-brand-ink">
              {confirmacion.token_seguimiento
                ? "Podrás consultar o cancelar tu reserva desde este mismo navegador."
                : "También la verás en Mi cuenta."}
            </p>

            <div className="flex flex-col gap-3 border-t border-brand-line pt-6 sm:flex-row sm:flex-wrap sm:items-center sm:justify-center">
              <Link
                to={"/reservas/codigo/" + encodeURIComponent(confirmacion.codigo_confirmacion)}
                className={boton + " bg-brand-orange text-brand-surface hover:bg-brand-brick"}
              >
                Consultar o cancelar mi reserva
              </Link>
              <Link to="/" className={boton + " border-2 border-brand-brick text-brand-brick hover:bg-brand-brick hover:text-brand-surface"}>
                Volver a la carta
              </Link>
              <Button variant="outline" className="min-h-12 w-full border-2 text-base sm:w-auto" onClick={() => setConfirmacion(null)}>
                Hacer otra reserva
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!sedeId) {
    return (
      <div className="page-container max-w-3xl mx-auto">
        <EmptyState
          icon={MapPin}
          title="Elige una sede para reservar"
          description="La disponibilidad de mesas depende de la sede que elijas."
          action={
            <Link to="/elegir-sede?regreso=/reservas">
              <Button variant="orange">Elegir sede</Button>
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="page-container mx-auto max-w-4xl">
      <div className="mb-8 text-center">
        <h1 className="font-display text-4xl font-extrabold text-brand-ink">Reserva tu mesa</h1>
        <p className="mx-auto mt-2 max-w-2xl text-lg text-brand-ink">
          Completa el formulario y te asignaremos la mesa ideal automáticamente.
        </p>
      </div>

      <div className="mb-8 flex flex-col gap-4 rounded-xl border border-brand-line bg-brand-surface p-5 shadow-card sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 space-y-1">
          <p className="flex min-w-0 items-center gap-2 font-display text-xl font-extrabold text-brand-ink">
            <MapPin className="h-5 w-5 shrink-0 text-brand-orange" aria-hidden="true" />
            <span className="truncate">Reservando en: {sede?.nombre ?? "Sede " + sedeId}</span>
          </p>
          {sede?.direccion && <p className="pl-7 text-base text-brand-muted">{sede.direccion}</p>}
          {formatearHorario12(sede?.hora_apertura, sede?.hora_cierre) && (
            <p className="flex items-center gap-2 pl-7 text-base text-brand-muted">
              <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
              {formatearHorario12(sede?.hora_apertura, sede?.hora_cierre)}
            </p>
          )}
        </div>
        <Link className="shrink-0" to="/elegir-sede?regreso=/reservas">
          <Button type="button" variant="outline" className="min-h-12 w-full border-2 sm:w-auto">Cambiar sede</Button>
        </Link>
      </div>

      {error && (
        <Alert variant="error" className="mb-6">
          {error}
        </Alert>
      )}

      <FormularioReserva
        onSubmit={handleSubmit}
        loading={loading}
        consultando={consultando}
        disponibilidad={disponibilidad}
        onConsultar={handleConsultar}
        sesionCliente={sesionCliente}
        valoresIniciales={valoresIniciales}
        sinMesas={sinMesas}
        onListaEspera={handleListaEspera}
        anotando={anotando}
        sede={sede}
      />
    </div>
  );
}
