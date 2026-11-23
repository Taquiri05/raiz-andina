import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { BellRing, CalendarDays, Users } from "lucide-react";
import { listaEsperaService } from "@/services/listaEsperaService";
import { sedeService } from "@/services/sedeService";
import { eliminarTokenListaEspera, obtenerTokenListaEspera } from "@/services/listaEsperaTokenStorage";
import { getErrorMessage } from "@/services/api";
import { formatearHora12 } from "@/utils/fechaHora";
import { useListaEsperaEnVivo } from "@/hooks/useListaEsperaEnVivo";
import { useSedeStore } from "@/store/sedeStore";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Alert, LoadingPage } from "@/components/ui/Spinner";

export const ETIQUETAS_LISTA_ESPERA = {
  ESPERANDO: "En la lista de espera",
  NOTIFICADO: "Se liberó una mesa",
  CONVERTIDA: "Reserva realizada",
  EXPIRADA: "Aviso vencido",
  CANCELADA: "Saliste de la lista",
};

export function varianteListaEspera(estado) {
  if (estado === "NOTIFICADO" || estado === "CONVERTIDA") return "success";
  if (estado === "CANCELADA" || estado === "EXPIRADA") return "danger";
  return "warning";
}

const TERMINADAS = ["CONVERTIDA", "EXPIRADA", "CANCELADA"];

const NO_ENCONTRADA =
  "No encontramos esta entrada en este dispositivo. Si te anotaste con tu cuenta, inicia sesión; " +
  "si lo hiciste como invitado, abre este enlace en el mismo navegador donde te anotaste.";

/** Parámetros con los que "Reservar ahora" precarga el formulario de reserva. */
export function parametrosDeReserva(entrada) {
  const params = new URLSearchParams({
    fecha: entrada.fecha,
    hora: entrada.hora.slice(0, 5),
    personas: String(entrada.num_personas),
    ocasion: entrada.tipo_ocasion,
  });
  return params.toString();
}

export default function ListaEsperaPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  // Se lee una vez por entrada: al salir se borra del almacenamiento, pero la pantalla sigue mostrándola.
  const token = useMemo(() => obtenerTokenListaEspera(id), [id]);
  const [entrada, setEntrada] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [aviso, setAviso] = useState("");
  const [saliendo, setSaliendo] = useState(false);

  const cargar = useCallback(async () => {
    try {
      const datos = await listaEsperaService.consultar(id, token);
      setEntrada(datos);
      setError("");
      if (TERMINADAS.includes(datos.estado)) eliminarTokenListaEspera(id);
    } catch (err) {
      setEntrada(null);
      setError(err?.response?.status === 404 ? NO_ENCONTRADA : getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [id, token]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  useListaEsperaEnVivo({
    id,
    token,
    activo: Boolean(entrada) && !TERMINADAS.includes(entrada.estado),
    onCambio: (cambio) => {
      if (cambio.estado === "NOTIFICADO") setAviso("Se liberó una mesa");
      cargar();
    },
  });

  const salir = async () => {
    setSaliendo(true);
    setError("");
    try {
      await listaEsperaService.salir(id, token);
      eliminarTokenListaEspera(id);
      setAviso("Saliste de la lista de espera.");
      await cargar();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaliendo(false);
    }
  };

  const reservarAhora = async () => {
    // La sede de la entrada pasa a ser la elegida; la disponibilidad se revalida al confirmar la reserva.
    try {
      const sedes = await sedeService.listar();
      const sede = sedes.find((s) => s.id === entrada.sede_id);
      if (sede) useSedeStore.getState().elegirSede(sede);
    } catch {
      /* si falla, se usa la sede ya elegida */
    }
    navigate("/reservas?" + parametrosDeReserva(entrada));
  };

  if (cargando) return <LoadingPage message="Consultando tu lugar en la lista..." />;

  if (!entrada) {
    return (
      <div className="page-container max-w-lg mx-auto space-y-4">
        <Alert variant="error">{error || NO_ENCONTRADA}</Alert>
        <div className="flex flex-col gap-3 sm:flex-row sm:justify-center">
          <Link to="/login" className="text-center text-brand-orange underline">Iniciar sesión</Link>
          <Link to="/reservas" className="text-center text-brand-orange underline">Hacer una reserva</Link>
        </div>
      </div>
    );
  }

  const activa = !TERMINADAS.includes(entrada.estado);

  return (
    <div className="page-container max-w-lg mx-auto space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex flex-wrap items-center gap-2">
            Lista de espera
            <Badge variant={varianteListaEspera(entrada.estado)} data-estado-lista-espera>
              {ETIQUETAS_LISTA_ESPERA[entrada.estado] || entrada.estado}
            </Badge>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="flex items-center gap-2 text-brand-ink">
            <CalendarDays className="h-5 w-5 text-brand-orange" aria-hidden="true" />
            {entrada.fecha} · {formatearHora12(entrada.hora)}
          </p>
          <p className="flex items-center gap-2 text-brand-ink">
            <Users className="h-5 w-5 text-brand-orange" aria-hidden="true" />
            {entrada.num_personas} {entrada.num_personas === 1 ? "persona" : "personas"}
          </p>

          <div role="status" aria-live="polite" className="space-y-3">
            {entrada.estado === "ESPERANDO" && (
              <p className="text-brand-ink" data-posicion-lista-espera>
                Tu posición en la lista: <strong>{entrada.posicion}</strong>. Te avisaremos aquí apenas se libere una mesa.
              </p>
            )}
            {entrada.estado === "NOTIFICADO" && (
              <Alert variant="success" data-lista-espera-notificado>
                <p className="flex items-center gap-2 font-medium">
                  <BellRing className="h-5 w-5" aria-hidden="true" /> Se liberó una mesa
                </p>
                <p className="mt-1">
                  Reserva ahora: otra persona puede tomarla antes si esperas
                  {entrada.vence_at ? " (el aviso vence a las " + formatearHora12(entrada.vence_at) + ")" : ""}.
                </p>
              </Alert>
            )}
            {entrada.estado === "CONVERTIDA" && <Alert variant="success">Ya reservaste tu mesa desde la lista de espera.</Alert>}
            {entrada.estado === "EXPIRADA" && (
              <Alert variant="info">
                Tu lugar venció porque no reservaste a tiempo o ya no hay margen para esa hora. Puedes volver a intentarlo.
              </Alert>
            )}
            {aviso && entrada.estado === "CANCELADA" && <Alert variant="info">{aviso}</Alert>}
          </div>
          {error && <Alert variant="error">{error}</Alert>}

          {entrada.estado === "NOTIFICADO" && (
            <Button type="button" variant="orange" className="w-full" onClick={reservarAhora}>
              Reservar ahora
            </Button>
          )}
          {activa && (
            <Button type="button" variant="outline" className="w-full" disabled={saliendo} onClick={salir}>
              {saliendo ? "Saliendo..." : "Salir de la lista"}
            </Button>
          )}
        </CardContent>
      </Card>
      <Link to="/reservas" className="block text-center text-brand-orange underline">
        Hacer otra reserva
      </Link>
    </div>
  );
}
