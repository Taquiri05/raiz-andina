import { BellRing, Clock } from "lucide-react";
import { useOutletContext } from "react-router-dom";
import { formatearHora12 } from "@/utils/fechaHora";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Paginador } from "@/components/admin/Paginador";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PanelTitulo } from "@/components/admin/PanelTitulo";

export const ETIQUETA_ESTADO = {
  RECIBIDO: "Recibido",
  EN_PREPARACION: "En preparación",
  LISTO: "Listo",
};

export const horaDeAlerta = formatearHora12;

/** /admin/sede/alertas — Alertas de pedido demorado del día (HU-25, HU-35). */
export default function AdminSedeAlertasPage() {
  const { alertasDemora } = useOutletContext();
  const { alertas, total, pagina, paginas, irAPagina, cargando, error, recargar } = alertasDemora;

  return (
    <div className="w-full min-w-0 space-y-5" data-pantalla="alertas-demora">
      <PanelTitulo titulo="Alertas de pedidos demorados">Pedidos pagados que llevan más tiempo del configurado sin cambiar de estado. Se avisa una sola vez por pedido y estado.</PanelTitulo>

      {error && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{error}</span>
            <Button variant="outline" size="sm" onClick={() => recargar()}>Reintentar</Button>
          </div>
        </Alert>
      )}

      {cargando && alertas.length === 0 ? (
        <LoadingPage message="Cargando alertas..." />
      ) : alertas.length === 0 && !error ? (
        <EmptyState
          icon={BellRing}
          title="Sin pedidos demorados hoy"
          description="Cuando un pedido pagado supere el tiempo de espera, aparecerá aquí al instante."
        />
      ) : (
        <ul className="space-y-3" aria-label="Alertas de hoy">
          {alertas.map((alerta) => (
            <li key={`${alerta.pedido_id}:${alerta.estado}`} data-alerta-demora={alerta.codigo}>
              <Card className="min-w-0">
                <CardContent className="pt-5 flex min-w-0 flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold text-brand-brick break-all">Pedido {alerta.codigo}</p>
                    <p className="flex items-center gap-1.5 text-sm text-brand-muted">
                      <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
                      Más de {alerta.umbral_min} min en «{ETIQUETA_ESTADO[alerta.estado] || alerta.estado}»
                      {alerta.alertado_at && <span> · avisado a las {horaDeAlerta(alerta.alertado_at)}</span>}
                    </p>
                  </div>
                  <Badge variant="danger">Demorado</Badge>
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}

      {total > 0 && (
        <Paginador total={total} page={pagina} pages={paginas} onChange={irAPagina} cargando={cargando} etiqueta="alertas" />
      )}
    </div>
  );
}
