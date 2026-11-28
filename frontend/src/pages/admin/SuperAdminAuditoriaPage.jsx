import { useEffect, useRef, useState } from "react";
import { Search, ShieldCheck, X } from "lucide-react";
import { adminService } from "@/services/adminService";
import { sedeService } from "@/services/sedeService";
import { usuarioService } from "@/services/usuarioService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Alert } from "@/components/ui/Spinner";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { FiltrosAuditoria } from "@/components/auditoria/FiltrosAuditoria";
import { PaginacionAuditoria } from "@/components/auditoria/PaginacionAuditoria";
import { ResumenAuditoria } from "@/components/auditoria/ResumenAuditoria";
import { TablaAuditoria } from "@/components/auditoria/TablaAuditoria";
import { FILTROS_AUDITORIA_VACIOS, filtrarEventosPagina, textoEventos, validarRangoFechas } from "@/utils/auditoria";
import { SuperAdminTitulo } from "./SuperAdminTitulo";
import "./super-admin-auditoria.css";

const sinVacios = (borrador) => Object.fromEntries(Object.entries(borrador).filter(([, v]) => v));

/**
 * /super-admin/auditoria — quién hizo cada cambio, en lenguaje legible (acciones, recursos y campos en español),
 * con filtros de consulta, búsqueda en la página visible y paginación del servidor.
 */
function PaginaAuditoria() {
  const [borrador, setBorrador] = useState(FILTROS_AUDITORIA_VACIOS);
  const [consulta, setConsulta] = useState({ page: 1, per_page: 20 });
  const [resultado, setResultado] = useState(null);
  const [sedes, setSedes] = useState([]);
  const [usuarios, setUsuarios] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [errorFiltros, setErrorFiltros] = useState("");
  const [expandido, setExpandido] = useState(null);
  const [busqueda, setBusqueda] = useState("");
  const buscador = useRef(null);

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
    setBusqueda("");
    setConsulta({ ...sinVacios(borrador), page: 1, per_page: consulta.per_page });
  };
  const quitar = (clave) => {
    setBorrador((actual) => ({ ...actual, [clave]: "" }));
    const { [clave]: _quitado, ...resto } = consulta;
    setConsulta({ ...resto, page: 1 });
  };
  const limpiar = () => {
    setBorrador(FILTROS_AUDITORIA_VACIOS);
    setBusqueda("");
    setConsulta({ page: 1, per_page: consulta.per_page });
  };

  const buscar = (texto) => {
    setBusqueda(texto);
    setExpandido(null);
  };

  const { page: _pagina, per_page: _tamano, ...filtrosAplicados } = consulta;
  const items = filtrarEventosPagina(resultado?.items ?? [], busqueda);
  const buscando = Boolean(busqueda.trim());

  return (
    <section className="super-admin-auditoria min-w-0">
      <SuperAdminTitulo
        titulo="Auditoría"
        descripcion="Consulta quién hizo cada cambio y compara los datos antes y después."
        icono={ShieldCheck}
      />

      <FiltrosAuditoria
        borrador={borrador} onCambiar={(nombre, valor) => setBorrador((actual) => ({ ...actual, [nombre]: valor }))}
        onAplicar={aplicar} onLimpiar={limpiar}
        onQuitar={quitar} consulta={filtrosAplicados} usuarios={usuarios} sedes={sedes} cargando={cargando}
      />
      {errorFiltros && <Alert variant="error" className="mb-4">No se pudieron cargar las opciones de filtros: {errorFiltros}</Alert>}
      <ResumenAuditoria />
      {error && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p>{error}</p>
            <Button type="button" variant="outline" className="auditoria-secundario" onClick={() => setConsulta({ ...consulta })}>Reintentar</Button>
          </div>
        </Alert>
      )}

      <div className="auditoria-resultados" aria-busy={cargando}>
        {cargando && !resultado && <p role="status" className="py-12 text-center text-base text-brand-muted">Cargando auditoría…</p>}
        {resultado && (
          <>
            <div className="auditoria-resultados-cabecera">
              <div>
                <p role="status" aria-live="polite" data-total-eventos>{textoEventos(resultado.total)}</p>
                {buscando && <p role="status" className="auditoria-coincidencias">{textoEventos(items.length)} en esta página</p>}
              </div>
              <div className="auditoria-busqueda">
                <label htmlFor="auditoria-buscar">Buscar en esta página</label>
                <div className="auditoria-busqueda-control">
                  <Search aria-hidden="true" />
                  <Input ref={buscador} id="auditoria-buscar" type="search" value={busqueda} onChange={(evento) => buscar(evento.target.value)}
                    placeholder="Buscar por usuario o recurso" autoComplete="off" />
                  {busqueda && (
                    <button type="button" aria-label="Limpiar búsqueda" onClick={() => { buscar(""); buscador.current?.focus(); }}>
                      <X aria-hidden="true" />
                    </button>
                  )}
                </div>
              </div>
            </div>
            <div role="region" data-scroll-interno tabIndex={0} aria-label="Eventos de auditoría" className="auditoria-tabla-region">
              <TablaAuditoria
                items={items} sedes={sedes} expandido={expandido}
                onAlternar={(id) => setExpandido((actual) => actual === id ? null : id)}
                mensajeVacio={buscando ? "No hay coincidencias en esta página." : undefined}
              />
            </div>
            <PaginacionAuditoria resultado={resultado} cargando={cargando}
              onPagina={(page) => setConsulta({ ...consulta, page })}
              onTamano={(per_page) => setConsulta({ ...consulta, page: 1, per_page })} />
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
