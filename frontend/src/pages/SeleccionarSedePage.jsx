import { formatearHorario12 } from "@/utils/fechaHora";
import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { MapPin, Clock, Phone, Check } from "lucide-react";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { Card, CardContent } from "@/components/ui/Card";
import { formatearTelefono } from "@/utils/peru";
import { LoadingPage, Alert } from "@/components/ui/Spinner";

/**
 * RF-MEN-00: el cliente elige su sede antes de ver la carta o pedir. Se
 * guarda en useSedeStore (persistido) para no volver a preguntar en cada
 * visita. Esta pantalla es la única pieza de este paso que toca el flujo
 * de "antes de la carta" — la carta en sí es del Paso 9.
 */
export default function SeleccionarSedePage() {
  const navigate = useNavigate();
  const { sedeId, elegirSede } = useSedeStore();
  const [searchParams] = useSearchParams();
  const [sedes, setSedes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    sedeService
      .listar()
      .then(setSedes)
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const onElegir = (sede) => {
    const carritoVaciado = useCarritoStore.getState().sincronizarSede(sede.id);
    elegirSede(sede);
    const regreso = searchParams.get("regreso") === "/reservas" ? "/reservas" : "/";
    navigate(regreso, carritoVaciado ? { state: { carritoVaciado: true } } : undefined);
  };

  if (loading) return <LoadingPage message="Buscando sedes..." />;

  return (
    <div className="page-container max-w-2xl mx-auto">
      <h1 className="font-display text-2xl font-bold text-brand-brick mb-2 text-center">
        Elige tu sede
      </h1>
      <p className="text-brand-muted text-center mb-8">
        La carta, el carrito y los tiempos de entrega dependen de la sede que elijas.
      </p>

      {error && (
        <Alert variant="error" className="mb-6">
          {error}
        </Alert>
      )}

      <div className="grid gap-4">
        {sedes.map((sede) => {
          const activa = sede.id === sedeId;
          return (
            <Card
              key={sede.id}
              role="button"
              tabIndex={0}
              onClick={() => onElegir(sede)}
              onKeyDown={(evento) => {
                if (evento.key === "Enter" || evento.key === " ") {
                  evento.preventDefault();
                  onElegir(sede);
                }
              }}
              aria-pressed={activa}
              className={`cursor-pointer text-left transition-shadow hover:shadow-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-orange focus-visible:ring-offset-2 ${
                activa ? "border-brand-orange ring-2 ring-brand-orange" : ""
              }`}
            >
              <CardContent className="pt-6 flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <h3 className="font-semibold text-brand-brick text-lg">{sede.nombre}</h3>
                  <p className="text-sm text-brand-muted flex items-start gap-1.5 mt-1 break-words">
                    <MapPin className="h-4 w-4 shrink-0" /> {sede.direccion}
                  </p>
                  <p className="text-sm text-brand-muted flex items-center gap-1.5 mt-1">
                    <Clock className="h-4 w-4 shrink-0" />
                    {formatearHorario12(sede.hora_apertura, sede.hora_cierre)}
                  </p>
                  {sede.telefono && (
                    <p className="text-sm text-brand-muted flex items-center gap-1.5 mt-1">
                      <Phone className="h-4 w-4 shrink-0" /> {formatearTelefono(sede.telefono)}
                    </p>
                  )}
                </div>
                {activa && <Check className="h-5 w-5 text-brand-orange shrink-0" />}
              </CardContent>
            </Card>
          );
        })}

        {sedes.length === 0 && !error && (
          <p className="text-center text-brand-muted py-12">
            No hay sedes activas en este momento.
          </p>
        )}
      </div>
    </div>
  );
}
