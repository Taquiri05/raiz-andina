import { camposDe, diferencias, tipoDetalle } from "@/utils/auditoria";
import { formatearFechaHora12ConSegundos } from "@/utils/fechaHora";

const TABLA = "w-full table-fixed border-separate border-spacing-0 text-base";
const CELDA = "break-words border-b border-brand-line px-3 py-2 align-top";

function TablaCamposCambiados({ filas }) {
  return (
    <table className={TABLA} data-tabla-cambios>
      <caption className="sr-only">Campos que cambiaron</caption>
      <thead>
        <tr className="bg-brand-cream text-left text-brand-ink">
          <th scope="col" className={CELDA + " w-1/4 font-bold"}>Campo</th>
          <th scope="col" className={CELDA + " font-bold"}>Antes</th>
          <th scope="col" className={CELDA + " font-bold"}>Después</th>
        </tr>
      </thead>
      <tbody>
        {filas.map((f) => (
          <tr key={f.campo}>
            <th scope="row" className={CELDA + " text-left font-semibold text-brand-ink"}>{f.etiqueta}</th>
            <td className={CELDA + " text-brand-muted"}>{f.antes}</td>
            <td className={CELDA + " font-semibold text-brand-ink"}>{f.despues}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TablaUnaCara({ filas, titulo }) {
  return (
    <table className={TABLA} data-tabla-datos>
      <caption className="sr-only">{titulo}</caption>
      <thead>
        <tr className="bg-brand-cream text-left text-brand-ink">
          <th scope="col" className={CELDA + " w-1/3 font-bold"}>Campo</th>
          <th scope="col" className={CELDA + " font-bold"}>Valor</th>
        </tr>
      </thead>
      <tbody>
        {filas.map((f) => (
          <tr key={f.campo}>
            <th scope="row" className={CELDA + " text-left font-semibold text-brand-ink"}>{f.etiqueta}</th>
            <td className={CELDA + " text-brand-ink"}>{f.valor}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Los datos completos (solo lectura, ya sanitizados por el servidor), plegados. */
function DatosCompletos({ fila }) {
  return (
    <details className="mt-3 text-base" data-datos-completos>
      <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold text-brand-accent focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent">
        Ver datos completos
      </summary>
      <div className="mt-2 grid gap-3 md:grid-cols-2">
        {[["Antes", fila.datos_antes], ["Después", fila.datos_despues]].map(([titulo, datos]) => (
          <div key={titulo} className="min-w-0">
            <h4 className="mb-1 font-semibold text-brand-ink">{titulo}</h4>
            <pre tabIndex={0} className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-brand-surface p-3 text-sm text-brand-ink" aria-label={`${titulo}: datos completos`}>
              {datos == null ? "Sin datos" : JSON.stringify(datos, null, 2)}
            </pre>
          </div>
        ))}
      </div>
    </details>
  );
}

/**
 * Detalle legible de un evento. Editar: tabla «Campo / Antes / Después» solo con lo que cambió; crear y eliminar: una cara;
 * iniciar sesión y exportar: sus metadatos (filtros, formato). Todo lo demás, plegado en «Ver datos completos».
 */
export function DetalleAuditoria({ fila, sedes = [] }) {
  const contexto = { sedes };
  const tipo = tipoDetalle(fila);
  let cuerpo;
  if (tipo === "comparar") {
    const { cambios, sinCambios } = diferencias(fila.datos_antes, fila.datos_despues, contexto);
    const visibles = cambios.filter((c) => c.campo !== "id");
    cuerpo = visibles.length > 0
      ? (
        <>
          <p className="mb-2 text-base font-semibold text-brand-ink">Campos que cambiaron</p>
          <TablaCamposCambiados filas={visibles} />
          {sinCambios.length > 0 && <p className="mt-2 text-base text-brand-muted">{sinCambios.length} {sinCambios.length === 1 ? "campo sin cambios" : "campos sin cambios"} (ver datos completos).</p>}
        </>
      )
      : <p className="text-base text-brand-muted">No cambió ningún dato visible (ver datos completos).</p>;
  } else if (tipo === "crear") {
    cuerpo = (<><p className="mb-2 text-base font-semibold text-brand-ink">Datos con los que se creó</p><TablaUnaCara titulo="Datos creados" filas={camposDe(fila.datos_despues, contexto)} /></>);
  } else if (tipo === "eliminar") {
    cuerpo = (<><p className="mb-2 text-base font-semibold text-brand-ink">Datos que se eliminaron</p><TablaUnaCara titulo="Datos eliminados" filas={camposDe(fila.datos_antes, contexto)} /></>);
  } else if (tipo === "metadatos") {
    const meta = camposDe(fila.datos_despues, contexto);
    cuerpo = (
      <>
        <p className="mb-2 text-base font-semibold text-brand-ink">{fila.accion === "LOGIN" ? "Inicio de sesión" : "Datos de la exportación"}</p>
        {meta.length > 0
          ? <TablaUnaCara titulo="Datos del evento" filas={meta} />
          : <p className="text-base text-brand-muted">{fila.accion === "LOGIN" ? `Inició sesión el ${formatearFechaHora12ConSegundos(fila.created_at)}${fila.ip ? ` desde la IP ${fila.ip}` : ""}.` : "No se guardaron filtros para esta exportación."}</p>}
      </>
    );
  } else {
    cuerpo = <p className="text-base text-brand-muted">Este evento no guardó datos adicionales.</p>;
  }
  const mostrarCompletos = tipo !== "vacio" && (fila.datos_antes || fila.datos_despues);
  return (
    <div data-detalle-auditoria={tipo} className="min-w-0">
      {cuerpo}
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-base">
        <dt className="font-semibold text-brand-muted">Identificador del recurso</dt>
        <dd className="text-brand-ink">{fila.entidad_id != null ? `#${fila.entidad_id}` : "—"}</dd>
        <dt className="font-semibold text-brand-muted">Tipo técnico</dt>
        <dd className="break-all font-mono text-sm text-brand-ink">{fila.entidad} · {fila.accion}</dd>
      </dl>
      {mostrarCompletos && <DatosCompletos fila={fila} />}
    </div>
  );
}
