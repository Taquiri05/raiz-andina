import { formatearHora12 } from "@/utils/fechaHora";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarDays, Clock, Users } from "lucide-react";
import { reservaService } from "@/services/reservaService";
import { getErrorMessage } from "@/services/api";
import { ETIQUETAS_RESERVA, varianteReserva } from "@/pages/ReservaDetallePage";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Alert, EmptyState, Spinner } from "@/components/ui/Spinner";

const POR_PAGINA = 5;

/** Reservas del cliente con sesión (más recientes primero), con acceso a consultarlas o cancelarlas. */
export function MisReservas() {
  const [pagina, setPagina] = useState(1);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(true);

  useEffect(() => {
    let vigente = true;
    setCargando(true);
    reservaService
      .misReservas({ pagina, por_pagina: POR_PAGINA })
      .then((respuesta) => vigente && (setDatos(respuesta), setError("")))
      .catch((err) => vigente && setError(getErrorMessage(err)))
      .finally(() => vigente && setCargando(false));
    return () => {
      vigente = false;
    };
  }, [pagina]);

  const totalPaginas = datos ? Math.max(1, Math.ceil(datos.total / POR_PAGINA)) : 1;

  return (
    <section aria-labelledby="mis-reservas-title" data-mis-reservas>
      <div className="mb-5 flex items-center gap-2">
        <CalendarDays className="h-6 w-6 text-brand-orange" aria-hidden="true" />
        <h2 id="mis-reservas-title" className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
          Mis reservas
        </h2>
      </div>

      {cargando && !datos && <Spinner label="Cargando tus reservas" />}
      {error && <Alert variant="error">{error}</Alert>}

      {datos && datos.reservas.length === 0 && (
        <EmptyState
          icon={CalendarDays}
          title="Aún no tienes reservas"
          description="Cuando reserves una mesa con tu cuenta, aparecerá aquí para que puedas consultarla o cancelarla."
          action={
            <Link
              to="/reservas"
              className="inline-flex min-h-11 items-center justify-center rounded-lg bg-brand-orange px-4 font-medium text-brand-surface transition hover:bg-brand-brick focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange"
            >
              Reservar una mesa
            </Link>
          }
        />
      )}

      {datos && datos.reservas.length > 0 && (
        <div className="space-y-4">
          {datos.reservas.map((reserva) => (
            <Card key={reserva.id}>
              <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
                <div className="min-w-0 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-mono text-lg font-bold tracking-wide text-brand-ink">{reserva.codigo_confirmacion}</h3>
                    <Badge variant={varianteReserva(reserva.estado)}>
                      {ETIQUETAS_RESERVA[reserva.estado] || reserva.estado}
                    </Badge>
                  </div>
                  <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-base font-medium text-brand-ink">
                    <span className="inline-flex items-center gap-1.5"><CalendarDays className="h-4 w-4 text-brand-orange" aria-hidden="true" />{reserva.fecha}</span>
                    <span className="inline-flex items-center gap-1.5"><Clock className="h-4 w-4 text-brand-orange" aria-hidden="true" />{formatearHora12(reserva.hora)}</span>
                    <span className="inline-flex items-center gap-1.5"><Users className="h-4 w-4 text-brand-orange" aria-hidden="true" />{reserva.num_personas}{" "}
                    {reserva.num_personas === 1 ? "persona" : "personas"}</span>
                  </p>
                </div>
                <Link
                  to={"/reservas/codigo/" + encodeURIComponent(reserva.codigo_confirmacion)}
                  className="inline-flex min-h-11 w-full items-center justify-center rounded-lg border-2 border-brand-brick px-4 text-sm font-bold text-brand-brick transition hover:bg-brand-brick hover:text-brand-surface focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:w-auto"
                >
                  Ver o cancelar
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {totalPaginas > 1 && (
        <nav aria-label="Paginación de reservas" className="mt-6 flex items-center justify-between gap-4">
          <Button type="button" variant="outline" disabled={pagina <= 1} onClick={() => setPagina((p) => p - 1)}>
            Anterior
          </Button>
          <p className="text-sm text-brand-ink text-center">Página {pagina} de {totalPaginas}</p>
          <Button type="button" variant="outline" disabled={pagina >= totalPaginas} onClick={() => setPagina((p) => p + 1)}>
            Siguiente
          </Button>
        </nav>
      )}
    </section>
  );
}
