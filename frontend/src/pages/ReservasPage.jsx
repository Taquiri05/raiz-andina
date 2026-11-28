import { formatearHorario12 } from "@/utils/fechaHora";
import { filasResumen, unirConfirmacion } from "@/utils/resumenReserva";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeftRight, CalendarCheck, CheckCircle, Clock, ConciergeBell, MapPin, Users } from "lucide-react";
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
import { imagenResponsiva } from "@/utils/imagenes";
import "./reservas-diseno.css";

function MarcoReservas({ sede, children, centrado = false }) {
  const url = sede?.portadas?.[0]?.url ?? sede?.portada_url;
  const foto = url ? imagenResponsiva(url, 1600) : null;
  return (
    <div className="reservas-escena">
      {foto && (
        <img key={url} className="reservas-portada" src={foto.src} srcSet={foto.srcSet} alt="" fetchpriority="high" onError={(e) => { e.currentTarget.hidden = true; }} />
      )}
      <div className={centrado ? "reservas-distribucion reservas-distribucion-centrada" : "reservas-distribucion"}>
        {children}
      </div>
    </div>
  );
}

function PresentacionReserva() {
  return (
    <div className="reservas-presentacion">
      <p className="reservas-etiqueta"><CalendarCheck aria-hidden="true" /> Reservas</p>
      <h1>Reserva tu mesa</h1>
      <p className="reservas-subtitulo">Vive la auténtica experiencia de la cocina ayacuchana</p>
      <p className="reservas-descripcion">Asegura tu mesa y disfruta de nuestros platos tradicionales en un ambiente cálido y familiar.</p>
      <ul className="reservas-ventajas">
        <li><ConciergeBell aria-hidden="true" /> Platos típicos de la región</li>
        <li><Users aria-hidden="true" /> Ideal para familias y amigos</li>
      </ul>
    </div>
  );
}

function SedeDeReserva({ sede, sedeId }) {
  const horario = formatearHorario12(sede?.hora_apertura, sede?.hora_cierre);
  return (
    <div className="reservas-sede">
      <MapPin aria-hidden="true" className="reservas-sede-icono" />
      <div className="reservas-sede-datos">
        <p className="font-extrabold">Reservando en: {sede?.nombre ?? "Sede " + sedeId}</p>
        {sede?.direccion && <p>{sede.direccion}</p>}
        {horario && <p><Clock aria-hidden="true" /> {horario}</p>}
      </div>
      <Link className="reservas-cambiar-sede" to="/elegir-sede?regreso=/reservas">
        <ArrowLeftRight aria-hidden="true" /> Cambiar sede
      </Link>
    </div>
  );
}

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
  // Refresca la sede guardada, incluida la galería editada desde el panel.
  useEffect(() => {
    if (!sedeId) return;
    let vigente = true;
    sedeService
      .listar()
      .then((sedes) => {
        const actual = sedes.find((x) => x.id === sedeId);
        if (vigente && actual) elegirSede(actual);
      })
      .catch(() => {});
    return () => { vigente = false; };
  }, [sedeId, elegirSede]);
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
      <MarcoReservas sede={sede} centrado>
        <Card className="reservas-panel reservas-confirmacion shadow-elevated">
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
              <p className="my-2 break-words font-mono text-3xl font-bold tracking-widest text-brand-orange sm:text-5xl" data-codigo-reserva>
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
              <Link to="/#carta" className={boton + " border-2 border-brand-brick text-brand-brick hover:bg-brand-brick hover:text-brand-surface"}>
                Volver a la carta
              </Link>
              <Button variant="outline" className="min-h-12 w-full border-2 text-base sm:w-auto" onClick={() => setConfirmacion(null)}>
                Hacer otra reserva
              </Button>
            </div>
          </CardContent>
        </Card>
      </MarcoReservas>
    );
  }

  if (!sedeId) {
    return (
      <MarcoReservas centrado>
        <div className="reservas-panel reservas-confirmacion">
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
      </MarcoReservas>
    );
  }

  return (
    <MarcoReservas sede={sede}>
      <PresentacionReserva />
      <FormularioReserva
        contextoSede={<SedeDeReserva sede={sede} sedeId={sedeId} />}
        aviso={error && <Alert variant="error">{error}</Alert>}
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
    </MarcoReservas>
  );
}
