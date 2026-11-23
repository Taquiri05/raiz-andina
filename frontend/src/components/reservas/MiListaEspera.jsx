import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BellRing } from "lucide-react";
import { listaEsperaService } from "@/services/listaEsperaService";
import { formatearHora12 } from "@/utils/fechaHora";
import { ETIQUETAS_LISTA_ESPERA, varianteListaEspera } from "@/pages/ListaEsperaPage";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";

/** Entradas activas de lista de espera del cliente con sesión. No se muestra si no tiene ninguna. */
export function MiListaEspera() {
  const [entradas, setEntradas] = useState([]);

  useEffect(() => {
    let vigente = true;
    listaEsperaService
      .mias()
      .then((r) => vigente && setEntradas(r.entradas || []))
      .catch(() => {
        /* es un complemento de Mi cuenta: si falla, simplemente no se muestra */
      });
    return () => {
      vigente = false;
    };
  }, []);

  if (entradas.length === 0) return null;

  return (
    <section aria-labelledby="mi-lista-espera-title" data-mi-lista-espera>
      <div className="mb-5 flex items-center gap-2">
        <BellRing className="h-6 w-6 text-brand-orange" aria-hidden="true" />
        <h2 id="mi-lista-espera-title" className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
          Mi lista de espera
        </h2>
      </div>
      <div className="space-y-4">
        {entradas.map((entrada) => (
          <Card key={entrada.id}>
            <CardContent className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
              <div className="min-w-0 space-y-1">
                <Badge variant={varianteListaEspera(entrada.estado)}>
                  {ETIQUETAS_LISTA_ESPERA[entrada.estado] || entrada.estado}
                </Badge>
                <p className="text-base font-medium text-brand-ink">
                  {entrada.fecha} · {formatearHora12(entrada.hora)} · {entrada.num_personas}{" "}
                  {entrada.num_personas === 1 ? "persona" : "personas"}
                  {entrada.posicion ? ` · lugar ${entrada.posicion}` : ""}
                </p>
              </div>
              <Link
                to={"/reservas/lista-espera/" + entrada.id}
                className="inline-flex min-h-11 w-full items-center justify-center rounded-lg border-2 border-brand-brick px-4 text-sm font-bold text-brand-brick transition hover:bg-brand-brick hover:text-brand-surface focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-brand-gold sm:w-auto"
              >
                Ver o salir
              </Link>
            </CardContent>
          </Card>
        ))}
      </div>
    </section>
  );
}
