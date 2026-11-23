import { filasResumen, textoPersonas } from "@/utils/resumenReserva";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CalendarDays, Clock, Search, SearchX, UserRound } from "lucide-react";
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
import { Card, CardContent } from "@/components/ui/Card";
import { Alert, LoadingPage } from "@/components/ui/Spinner";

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
    <Card className="shadow-card">
      <CardContent className="p-5 sm:p-6">
        <form onSubmit={buscar} className="flex flex-col gap-3 sm:flex-row sm:items-start" noValidate data-buscador-reserva>
          <div className="min-w-0 flex-1">
            <FormField label="Código de reserva" error={errorCampo}>
              <Input
                value={texto}
                onChange={(e) => setTexto(e.target.value)}
                placeholder="RES-K7M2"
                autoComplete="off"
                autoCapitalize="characters"
                className="min-h-12 font-mono text-base uppercase tracking-wide"
                error={errorCampo}
              />
            </FormField>
          </div>
          <Button type="submit" variant="orange" className="min-h-12 w-full px-6 text-base font-bold sm:mt-7 sm:w-auto">
            <Search className="h-5 w-5" aria-hidden="true" />
            Buscar reserva
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

export default function ReservaDetallePage() {
  const { codigo } = useParams();
  // Se lee una vez por código: al cancelar se borra del almacenamiento, pero la pantalla sigue mostrando la reserva.
  const token = useMemo(() => (codigo ? obtenerTokenReserva(codigo) : null), [codigo]);
  const [reserva, setReserva] = useState(null);
  const [sede, setSede] = useState(null);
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

  // El nombre y la dirección de la sede salen de la lista pública de sedes (la reserva solo trae su id).
  useEffect(() => {
    if (!reserva?.sede_id) return;
    let vigente = true;
    sedeService
      .listar()
      .then((sedes) => vigente && setSede(sedes.find((s) => s.id === reserva.sede_id) || null))
      .catch(() => {});
    return () => {
      vigente = false;
    };
  }, [reserva?.sede_id]);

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

  const encabezado = (
    <div className="text-center">
      <h1 className="font-display text-4xl font-extrabold text-brand-ink">Consulta tu reserva</h1>
      <p className="mx-auto mt-2 max-w-xl text-lg text-brand-ink">Busca tu reserva con el código que recibiste y cancélala si ya no la necesitas.</p>
    </div>
  );

  if (!codigo) {
    return (
      <div className="page-container mx-auto max-w-2xl space-y-6">
        {encabezado}
        <BuscadorCodigo />
      </div>
    );
  }

  if (cargando) return <LoadingPage message="Consultando tu reserva..." />;

  if (!reserva) {
    return (
      <div className="page-container mx-auto max-w-2xl space-y-6">
        {encabezado}
        <BuscadorCodigo inicial={codigo} />
        <Card>
          <CardContent className="space-y-4 p-6 text-center">
            <SearchX className="mx-auto h-12 w-12 text-brand-orange" aria-hidden="true" />
            <Alert variant="error">{error || NO_ENCONTRADA}</Alert>
            <div className="flex flex-col gap-3 sm:flex-row sm:justify-center">
              <Link to="/login" className="inline-flex min-h-12 items-center justify-center rounded-lg border-2 border-brand-brick px-5 text-base font-bold text-brand-brick hover:bg-brand-brick hover:text-brand-surface focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold">
                Iniciar sesión
              </Link>
              <Link to="/reservas" className="inline-flex min-h-12 items-center justify-center rounded-lg bg-brand-orange px-5 text-base font-bold text-brand-surface hover:bg-brand-brick focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold">
                Hacer una reserva
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  const cancelable = ["pendiente", "confirmada"].includes(reserva.estado);
  const filas = filasResumen({ reserva, sede, sedeId: reserva.sede_id, incluirNombre: true });
  const porClave = Object.fromEntries(filas.map((f) => [f.clave, f.valor]));

  return (
    <div className="page-container mx-auto max-w-2xl space-y-6">
      {encabezado}
      <BuscadorCodigo inicial={reserva.codigo_confirmacion} />

      <Card className="shadow-elevated">
        <CardContent className="space-y-5 p-5 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0">
              <p className="text-sm font-semibold uppercase tracking-wide text-brand-muted">Código de reserva</p>
              <p className="break-all font-mono text-2xl font-bold tracking-wider text-brand-orange sm:text-3xl">{reserva.codigo_confirmacion}</p>
            </div>
            <Badge variant={varianteReserva(reserva.estado)} className="px-4 py-2 text-base" data-estado-reserva>
              {ETIQUETAS_RESERVA[reserva.estado] || reserva.estado}
            </Badge>
          </div>

          <FilasReserva filas={filas} />

          <div role="status" aria-live="polite">
            {aviso && <Alert variant="success">{aviso}</Alert>}
          </div>
          {error && <Alert variant="error">{error}</Alert>}

          <div className="flex flex-col gap-3 border-t border-brand-line pt-5 sm:flex-row sm:items-center sm:justify-between">
            <BotonCopiarCodigo codigo={reserva.codigo_confirmacion} className="w-full sm:w-auto" />
            {cancelable && (
              <Button
                type="button"
                variant="ghost"
                className="min-h-12 w-full text-base font-semibold text-brand-error underline underline-offset-4 hover:bg-brand-cream sm:w-auto"
                onClick={() => setConfirmando(true)}
              >
                Cancelar reserva
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <Modal open={confirmando} onClose={() => !cancelando && setConfirmando(false)} title="¿Cancelar esta reserva?">
        <div className="space-y-5">
          <p className="text-base text-brand-ink">
            ¿Seguro que quieres cancelar esta reserva? La mesa quedará libre para otros clientes.
          </p>
          <FilasReserva
            filas={[
              { icono: CalendarDays, etiqueta: "Reserva " + reserva.codigo_confirmacion, valor: porClave.fecha },
              { icono: Clock, etiqueta: "Hora", valor: porClave.hora },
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

      <div className="flex flex-col gap-3 sm:flex-row sm:justify-center">
        <Link to="/reservas" className="inline-flex min-h-12 items-center justify-center rounded-lg border-2 border-brand-brick px-5 text-base font-bold text-brand-brick hover:bg-brand-brick hover:text-brand-surface focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold">
          Hacer otra reserva
        </Link>
        <Link to="/" className="inline-flex min-h-12 items-center justify-center rounded-lg px-5 text-base font-bold text-brand-brick underline underline-offset-4 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold">
          Volver a la carta
        </Link>
      </div>
    </div>
  );
}
