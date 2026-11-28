import { useEffect, useState } from "react";
import { CalendarDays, Download, PencilLine, Users } from "lucide-react";
import { adminService } from "@/services/adminService";
import { hoyLimaISO, sumarDias } from "@/utils/movimientos";

const METRICAS = [
  { etiqueta: "Eventos hoy", icono: CalendarDays },
  { etiqueta: "Ediciones", accion: "EDITAR", icono: PencilLine },
  { etiqueta: "Inicios de sesión", accion: "LOGIN", icono: Users },
  { etiqueta: "Exportaciones", accion: "EXPORTAR", icono: Download },
];

const numeros = new Intl.NumberFormat("es-PE");
const porcentaje = new Intl.NumberFormat("es-PE", { maximumFractionDigits: 1, signDisplay: "exceptZero" });

async function contarDia(fecha, accion) {
  const { total } = await adminService.listarAuditoria({ fecha_desde: fecha, fecha_hasta: fecha, per_page: 1, ...(accion && { accion }) });
  return Number.isInteger(total) ? total : null;
}

function Comparacion({ hoy, ayer }) {
  if (hoy === null || ayer === null) return <p className="auditoria-metrica-nota">Comparación no disponible</p>;
  const variacion = ayer === 0 ? (hoy === 0 ? 0 : null) : (hoy - ayer) * 100 / ayer;

  return (
    <div className="auditoria-metrica-comparacion">
      <span data-variacion={variacion === null || variacion === 0 ? "igual" : variacion > 0 ? "sube" : "baja"}>
        {variacion === null ? "Sin base" : `${porcentaje.format(variacion)} %`}
      </span>
      <small>vs. ayer ({numeros.format(ayer)})</small>
    </div>
  );
}

export function ResumenAuditoria() {
  const [resumen, setResumen] = useState(null);

  useEffect(() => {
    let vigente = true;
    const hoy = hoyLimaISO();
    const ayer = sumarDias(hoy, -1);
    const consultas = METRICAS.flatMap(({ accion }) => [contarDia(hoy, accion), contarDia(ayer, accion)]);

    Promise.allSettled(consultas).then((resultados) => {
      if (vigente) setResumen(resultados.map((resultado) => resultado.status === "fulfilled" ? resultado.value : null));
    });
    return () => { vigente = false; };
  }, []);

  return (
    <section className="auditoria-resumen" aria-label="Actividad de hoy en hora de Lima" aria-busy={resumen === null}>
      {METRICAS.map(({ etiqueta, icono: Icono }, indice) => {
        const hoy = resumen?.[indice * 2];
        const ayer = resumen?.[indice * 2 + 1];
        return (
          <div key={etiqueta} className="auditoria-metrica">
            <span className="auditoria-metrica-icono" aria-hidden="true"><Icono /></span>
            <p>{etiqueta}<strong>{resumen === null ? "Cargando…" : hoy === null ? "No disponible" : numeros.format(hoy)}</strong></p>
            {resumen && <Comparacion hoy={hoy} ayer={ayer} />}
          </div>
        );
      })}
    </section>
  );
}
