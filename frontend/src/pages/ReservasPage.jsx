import { formatearHorario12 } from "@/utils/fechaHora";
import { filasResumen, unirConfirmacion } from "@/utils/resumenReserva";
import { useEffect, useMemo, useRef, useState } from "react";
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
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { imagenResponsiva } from "@/utils/imagenes";
import "./reservas-diseno.css";
import "./consulta-reserva.css";

export function MarcoReservas({ sede, children, centrado = false, className }) {
  const url = sede?.portadas?.[0]?.url ?? sede?.portada_url;
  const foto = url ? imagenResponsiva(url, 1600) : null;
  return (
    <div className={className ? "reservas-escena " + className : "reservas-escena"}>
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
  const tituloConfirmacion = useRef(null);
  const [sinMesas, setSinMesas] = useState(false);
  const [anotando, setAnotando] = useState(false);
  const navigate = useNavigate();
  useEffect(() => {
    if (!confirmacion) return;
    window.scrollTo({ top: 0, behavior: "instant" });
    tituloConfirmacion.current?.focus({ preventScroll: true });
  }, [confirmacion]);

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
    return (
      <MarcoReservas sede={sede} centrado className="consulta-reserva consulta-reserva--confirmacion">
        <section className="consulta-reserva__contenido" aria-labelledby="reserva-confirmacion-titulo">
          <header className="consulta-reserva__encabezado">
            <div>
              <CheckCircle aria-hidden="true" />
              <h1 id="reserva-confirmacion-titulo" ref={tituloConfirmacion} tabIndex={-1}>¡Reserva confirmada!</h1>
            </div>
            <p>Tu mesa ha sido asignada. Guarda tu código de confirmación.</p>
          </header>

          <Card className="reservas-panel consulta-reserva__panel">
            <div className="consulta-reserva__detalle">
              <div className="consulta-reserva__ficha">
                <div className="consulta-reserva__codigo">
                  <CalendarCheck aria-hidden="true" />
                  <div>
                    <p>Código de confirmación</p>
                    <strong data-codigo-reserva>{confirmacion.codigo_confirmacion}</strong>
                  </div>
                </div>
                <FilasReserva filas={filas} />
              </div>

              <p className="consulta-reserva__nota">
                {confirmacion.token_seguimiento
                  ? "Podrás consultar o cancelar tu reserva desde este mismo navegador."
                  : "También la verás en Mi cuenta."}
              </p>
            </div>

            <div className="consulta-reserva__acciones">
              <BotonCopiarCodigo codigo={confirmacion.codigo_confirmacion} className="consulta-reserva__copiar" />
              <div className="consulta-reserva__enlaces">
                <Link
                  to={"/reservas/codigo/" + encodeURIComponent(confirmacion.codigo_confirmacion)}
                  className="consulta-reserva__primario"
                >
                  Consultar o cancelar mi reserva
                </Link>
                <Button variant="outline" className="consulta-reserva__secundario" onClick={() => setConfirmacion(null)}>
                  Hacer otra reserva
                </Button>
                <Link to="/#carta" className="consulta-reserva__enlace">Volver a la carta</Link>
              </div>
            </div>
          </Card>
        </section>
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
