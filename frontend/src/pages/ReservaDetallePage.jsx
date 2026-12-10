import { filasResumen, textoPersonas } from "@/utils/resumenReserva";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CalendarCheck, CalendarDays, Clock, Search, SearchX, UserRound } from "lucide-react";
import { reservaService } from "@/services/reservaService";
import { sedeService } from "@/services/sedeService";
import { eliminarTokenReserva, obtenerTokenReserva } from "@/services/reservaTokenStorage";
import { getErrorMessage } from "@/services/api";
import { useReservaEnVivo } from "@/hooks/useReservaEnVivo";
import { BotonCopiarCodigo } from "@/components/pedido/BotonCopiarCodigo";
import { FilasReserva } from "@/components/reservas/FilasReserva";
import { Modal } from "@/components/admin/AdminCards";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/Label";
import { Card } from "@/components/ui/Card";
import { Alert, LoadingPage } from "@/components/ui/Spinner";
import { MarcoReservas } from "@/pages/ReservasPage";
import { useSedeStore } from "@/store/sedeStore";
import "./consulta-reserva.css";

export const ETIQUETAS_RESERVA = {
  pendiente: "Pendiente",
  confirmada: "Confirmada",
  asistio: "Asistió",
  completada: "Completada",
  cancelada: "Cancelada",
};

export function varianteReserva(estado) {
  if (estado === "cancelada") return "danger";
  if (estado === "confirmada" || estado === "completada" || estado === "asistio") return "success";
  return "warning";
}

const MENSAJES_EVENTO = {
  creada: "Tu reserva fue registrada.",
  cancelada: "Tu reserva fue cancelada.",
  asistio: "Registramos tu llegada.",
};

const NO_ENCONTRADA =
  "No encontramos esta reserva en este dispositivo. Si reservaste con tu cuenta, inicia sesión; " +
  "si reservaste como invitado, abre este enlace en el mismo navegador donde reservaste.";

/** Acepta RES-XXXX y los códigos anteriores POLL-XXXXXX, sin distinguir mayúsculas; «K7M2» se completa a «RES-K7M2». */
export function normalizarCodigoReserva(texto) {
  const limpio = String(texto || "").trim().toUpperCase().replace(/\s+/g, "");
  if (/^[A-Z0-9]{4}$/.test(limpio)) return "RES-" + limpio;
  return limpio;
}

const CODIGO_VALIDO = /^(RES|POLL)-[A-Z0-9-]{3,16}$/;

function BuscadorCodigo({ inicial = "" }) {
  const navigate = useNavigate();
  const [texto, setTexto] = useState(inicial);
  const [errorCampo, setErrorCampo] = useState("");

  const buscar = (e) => {
    e.preventDefault();
    const codigo = normalizarCodigoReserva(texto);
    if (!CODIGO_VALIDO.test(codigo)) {
      setErrorCampo("Escribe un código válido, por ejemplo RES-K7M2 (también sirven los códigos que empiezan con POLL-).");
      return;
    }
    setErrorCampo("");
    navigate("/reservas/codigo/" + encodeURIComponent(codigo));
  };

  return (
    <form onSubmit={buscar} className="consulta-reserva__buscador" noValidate data-buscador-reserva>
      <FormField label="Código de reserva" error={errorCampo}>
        <Input
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder="RES-K7M2"
          autoComplete="off"
          autoCapitalize="characters"
          className="min-h-11 text-base uppercase"
          error={errorCampo}
        />
      </FormField>
      <Button type="submit" variant="orange" className="min-h-11 px-6 text-base font-bold">
        <Search className="h-5 w-5" aria-hidden="true" />
        Buscar reserva
      </Button>
    </form>
  );
}

export default function ReservaDetallePage() {
  const { codigo } = useParams();
  // Se lee una vez por código: al cancelar se borra del almacenamiento, pero la pantalla sigue mostrando la reserva.
  const token = useMemo(() => (codigo ? obtenerTokenReserva(codigo) : null), [codigo]);
  const [reserva, setReserva] = useState(null);
  const [sede, setSede] = useState(null);
  const sedeElegida = useSedeStore((estado) => estado.sede);
  const sedeConsultaId = reserva?.sede_id ?? sedeElegida?.id;
  const [cargando, setCargando] = useState(Boolean(codigo));
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [confirmando, setConfirmando] = useState(false);
  const [cancelando, setCancelando] = useState(false);

  const cargar = useCallback(async () => {
    if (!codigo) return;
    try {
      const datos = await reservaService.consultarPorCodigo(codigo, token);
      setReserva(datos);
      setError("");
      if (["cancelada", "completada"].includes(datos.estado)) eliminarTokenReserva(codigo);
    } catch (err) {
      setReserva(null);
      setError(err?.response?.status === 404 ? NO_ENCONTRADA : getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [codigo, token]);

  useEffect(() => {
    setCargando(Boolean(codigo));
    setReserva(null);
    setAviso("");
    cargar();
  }, [cargar, codigo]);

  // La misma galería pública aporta la portada y los datos de la sede de la reserva.
  useEffect(() => {
    let vigente = true;
    sedeService
      .listar()
      .then((sedes) => {
        if (vigente) setSede(sedeConsultaId ? sedes.find((s) => s.id === sedeConsultaId) ?? null : sedes[0] ?? null);
      })
      .catch(() => {});
    return () => {
      vigente = false;
    };
  }, [sedeConsultaId]);

  useReservaEnVivo({
    codigo,
    reservaId: reserva?.id,
    token,
    activo: Boolean(reserva) && !["cancelada", "completada"].includes(reserva.estado),
    onCambio: (cambio) => {
      setAviso(MENSAJES_EVENTO[cambio.evento] || "Tu reserva se actualizó.");
      cargar();
    },
  });

  const cancelar = async () => {
    setCancelando(true);
    setError("");
    try {
      await reservaService.cancelarPorCodigo(codigo, token);
      eliminarTokenReserva(codigo);
      setConfirmando(false);
      setAviso("Tu reserva fue cancelada.");
      await cargar();
    } catch (err) {
      setConfirmando(false);
      setError(getErrorMessage(err));
    } finally {
      setCancelando(false);
    }
  };

  const cancelable = reserva && ["pendiente", "confirmada"].includes(reserva.estado);
  const filas = reserva ? filasResumen({
    reserva,
    sede: sede?.id === reserva.sede_id ? sede : null,
    sedeId: reserva.sede_id,
    incluirNombre: true,
  }) : [];
  const fechaResumen = filas.find((fila) => fila.clave === "fecha")?.valor;
  const horaResumen = filas.find((fila) => fila.clave === "hora")?.valor;
  const avisoVisible = aviso || (reserva?.estado === "asistio" ? MENSAJES_EVENTO.asistio : "");

  return (
    <MarcoReservas sede={sede ?? sedeElegida} centrado className="consulta-reserva">
      <section className="consulta-reserva__contenido" aria-labelledby="consulta-reserva-titulo">
        <header className="consulta-reserva__encabezado">
          <div>
            <CalendarCheck aria-hidden="true" />
            <h1 id="consulta-reserva-titulo">Consulta tu reserva</h1>
          </div>
          <p>Busca tu reserva con el código que recibiste y cancélala si ya no la necesitas.</p>
        </header>

        <Card className="reservas-panel consulta-reserva__panel">
          <BuscadorCodigo key={codigo ?? ""} inicial={reserva?.codigo_confirmacion ?? codigo} />

          {cargando && <LoadingPage message="Consultando tu reserva..." />}

          {codigo && !cargando && !reserva && (
            <div className="consulta-reserva__sin-resultado">
              <SearchX className="mx-auto h-10 w-10 text-brand-orange" aria-hidden="true" />
              <Alert variant="error">{error || NO_ENCONTRADA}</Alert>
              <div className="consulta-reserva__enlaces">
                <Link to="/login" className="consulta-reserva__secundario">Iniciar sesión</Link>
                <Link to="/reservas" className="consulta-reserva__enlace">Hacer una reserva</Link>
              </div>
            </div>
          )}

          {!cargando && reserva && (
            <>
              <div className="consulta-reserva__detalle">
                <div className="consulta-reserva__ficha">
                  <div className="consulta-reserva__codigo">
                    <CalendarCheck aria-hidden="true" />
                    <div>
                      <p>Código de reserva</p>
                      <strong>{reserva.codigo_confirmacion}</strong>
                    </div>
                    <Badge variant={varianteReserva(reserva.estado)} className="consulta-reserva__estado" data-estado-reserva>
                      {ETIQUETAS_RESERVA[reserva.estado] || reserva.estado}
                    </Badge>
                  </div>
                  <FilasReserva filas={filas} />
                </div>

                <div aria-live="polite">
                  {avisoVisible && <Alert variant="success" className="consulta-reserva__aviso">{avisoVisible}</Alert>}
                </div>
                {error && <Alert variant="error" className="consulta-reserva__aviso">{error}</Alert>}
              </div>

              <div className="consulta-reserva__acciones">
                <BotonCopiarCodigo codigo={reserva.codigo_confirmacion} className="consulta-reserva__copiar" />
                <div className="consulta-reserva__enlaces">
                  <Link to="/reservas" className="consulta-reserva__secundario">Hacer otra reserva</Link>
                  <Link to="/" className="consulta-reserva__enlace">Volver a la carta</Link>
                </div>
                {cancelable && (
                  <Button
                    type="button"
                    variant="ghost"
                    className="consulta-reserva__cancelar min-h-11 text-base font-semibold text-brand-error underline underline-offset-4 hover:bg-brand-cream"
                    onClick={() => setConfirmando(true)}
                  >
                    Cancelar reserva
                  </Button>
                )}
              </div>
            </>
          )}
        </Card>
      </section>

      {reserva && (
        <Modal open={confirmando} onClose={() => !cancelando && setConfirmando(false)} title="¿Cancelar esta reserva?">
          <div className="space-y-5">
            <p className="text-base text-brand-ink">
              ¿Seguro que quieres cancelar esta reserva? La mesa quedará libre para otros clientes.
            </p>
            <FilasReserva
              filas={[
                { icono: CalendarDays, etiqueta: "Reserva " + reserva.codigo_confirmacion, valor: fechaResumen },
                { icono: Clock, etiqueta: "Hora", valor: horaResumen },
                { icono: UserRound, etiqueta: "Personas", valor: textoPersonas(reserva.num_personas) },
              ]}
            />
            <div className="flex flex-col gap-3">
              <Button type="button" variant="orange" className="min-h-12 w-full text-base" disabled={cancelando} onClick={cancelar}>
                {cancelando ? "Cancelando..." : "Sí, cancelar mi reserva"}
              </Button>
              <Button type="button" variant="outline" className="min-h-12 w-full border-2 text-base" disabled={cancelando} onClick={() => setConfirmando(false)}>
                No, conservarla
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </MarcoReservas>
  );
}
