import { useEffect, useState } from "react";
import { adminService } from "@/services/adminService";
import { sedeService } from "@/services/sedeService";
import { usuarioService } from "@/services/usuarioService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Spinner";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { FiltrosAuditoria } from "@/components/auditoria/FiltrosAuditoria";
import { TablaAuditoria } from "@/components/auditoria/TablaAuditoria";
import { FILTROS_AUDITORIA_VACIOS, textoEventos, validarRangoFechas } from "@/utils/auditoria";

const sinVacios = (borrador) => Object.fromEntries(Object.entries(borrador).filter(([, v]) => v));

/**
 * /super-admin/auditoria — quién hizo cada cambio, en lenguaje legible (acciones, recursos y campos en español),
 * con filtros (usuario agrupado, sede, entidad, acción, fechas), chips de filtros aplicados y paginación de 20 en 20.
 */
function PaginaAuditoria() {
  const [borrador, setBorrador] = useState(FILTROS_AUDITORIA_VACIOS);
  const [consulta, setConsulta] = useState({ page: 1 });
  const [resultado, setResultado] = useState(null);
  const [sedes, setSedes] = useState([]);
  const [usuarios, setUsuarios] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [errorFiltros, setErrorFiltros] = useState("");
  const [expandido, setExpandido] = useState(null);

  useEffect(() => {
    let vigente = true;
    Promise.all([sedeService.listarAdmin(), usuarioService.listar()])
      .then(([s, u]) => { if (vigente) { setSedes(s); setUsuarios(u); } })
      .catch((err) => { if (vigente) setErrorFiltros(getErrorMessage(err)); });
    return () => { vigente = false; };
  }, []);

  useEffect(() => {
    let vigente = true;
    setCargando(true);
    setError("");
    setExpandido(null);
    adminService.listarAuditoria(consulta)
      .then((datos) => { if (vigente) setResultado(datos); })
      .catch((err) => { if (vigente) { setError(getErrorMessage(err)); setResultado(null); } })
      .finally(() => { if (vigente) setCargando(false); });
    return () => { vigente = false; };
  }, [consulta]);

  const aplicar = (event) => {
    event.preventDefault();
    if (validarRangoFechas(borrador.fecha_desde, borrador.fecha_hasta)) return;
    setConsulta({ ...sinVacios(borrador), page: 1 });
  };
  const quitar = (clave) => {
    setBorrador((actual) => ({ ...actual, [clave]: "" }));
    const { [clave]: _quitado, ...resto } = consulta;
    setConsulta({ ...resto, page: 1 });
  };
  const { page: _pagina, ...filtrosAplicados } = consulta;

  return (
    <section className="min-w-0">
      <h2 className="font-display text-2xl font-bold text-brand-brick">Auditoría</h2>
      <p className="mb-6 text-base text-brand-muted">Consulta quién hizo cada cambio y compara los datos antes y después.</p>

      <FiltrosAuditoria
        borrador={borrador} onCambiar={(nombre, valor) => setBorrador((actual) => ({ ...actual, [nombre]: valor }))}
        onAplicar={aplicar} onLimpiar={() => { setBorrador(FILTROS_AUDITORIA_VACIOS); setConsulta({ page: 1 }); }}
        onQuitar={quitar} consulta={filtrosAplicados} usuarios={usuarios} sedes={sedes} cargando={cargando}
      />
      {errorFiltros && <Alert variant="error" className="mb-4">No se pudieron cargar las opciones de filtros: {errorFiltros}</Alert>}
      {error && <div role="alert" className="mb-4"><Alert variant="error">{error}</Alert><Button variant="outline" className="mt-2 text-base" onClick={() => setConsulta({ ...consulta })}>Reintentar</Button></div>}

      <div aria-busy={cargando}>
        {cargando ? <p role="status" className="py-12 text-center text-base text-brand-muted">Cargando auditoría...</p> : resultado && (
          <>
            <p role="status" aria-live="polite" data-total-eventos className="mb-2 text-base font-semibold text-brand-ink">{textoEventos(resultado.total)}</p>
            <div role="region" data-scroll-interno tabIndex={0} aria-label="Eventos de auditoría; desplázate horizontalmente para ver todas las columnas" className="overflow-x-auto rounded-lg border border-brand-line bg-brand-surface focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2">
              <TablaAuditoria
                items={resultado.items} sedes={sedes} expandido={expandido}
                onAlternar={(id) => setExpandido(expandido === id ? null : id)}
              />
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <p className="text-base text-brand-muted">Página {resultado.page} de {Math.max(resultado.pages, 1)}</p>
              <div className="flex gap-2">
                <Button variant="outline" className="text-base" disabled={resultado.page <= 1} onClick={() => setConsulta({ ...consulta, page: resultado.page - 1 })}>Anterior</Button>
                <Button variant="outline" className="text-base" disabled={resultado.page >= resultado.pages} onClick={() => setConsulta({ ...consulta, page: resultado.page + 1 })}>Siguiente</Button>
              </div>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

export default function SuperAdminAuditoriaPage() {
  return (
    <ErrorBoundary>
      <PaginaAuditoria />
    </ErrorBoundary>
  );
}
