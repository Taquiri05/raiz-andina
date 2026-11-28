import { useEffect, useMemo, useState } from "react";
import { CalendarDays, ChartNoAxesColumnIncreasing, Download, FileSpreadsheet, FileText, ListFilter, RotateCw } from "lucide-react";
import { io } from "socket.io-client";
import { adminService } from "@/services/adminService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Spinner";
import { ContenidoReporte } from "@/components/reportes/ContenidoReporte";
import { EsqueletoReporte } from "@/components/reportes/EsqueletoReporte";
import { diasEntre, formatearFechaPeruana, hoyLimaISO, parsearFechaPeruana, validarRangoPersonalizado } from "@/utils/movimientos";
import { RANGOS_RAPIDOS, rangoRapido } from "@/utils/reportesVentas";
import "./reportes-ventas.css";

const CONTROL = "min-h-11 w-full rounded-[10px] border border-brand-field bg-brand-surface px-3 py-2 text-base font-medium focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-brand-accent focus-visible:ring-offset-2";
const SOCKET_URL = (import.meta.env.VITE_API_URL || "http://localhost:5000/api").replace(/\/api\/?$/, "");

export default function ReportesVentasPage({ sedeIdInicial = null, puedeCambiarSede = false }) {
  const hoy = useMemo(() => hoyLimaISO(), []);
  const inicial = useMemo(() => rangoRapido("30D", hoy), [hoy]);
  // Los campos se escriben en dd/mm/aaaa; la consulta y la API usan AAAA-MM-DD.
  const [borrador, setBorrador] = useState({ desde: formatearFechaPeruana(inicial.desde), hasta: formatearFechaPeruana(inicial.hasta) });
  const [erroresFecha, setErroresFecha] = useState({});
  const [consulta, setConsulta] = useState(inicial);
  const [orden, setOrden] = useState("monto");
  const [sedeId, setSedeId] = useState(sedeIdInicial);
  const [sedes, setSedes] = useState([]);
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [recarga, setRecarga] = useState(0);
  const [exportando, setExportando] = useState("");
  const [exportacionLarga, setExportacionLarga] = useState(null);

  useEffect(() => { setSedeId(sedeIdInicial); }, [sedeIdInicial]);
  useEffect(() => {
    if (!puedeCambiarSede) return;
    sedeService.listarAdmin().then(setSedes).catch((err) => setError(getErrorMessage(err)));
  }, [puedeCambiarSede]);
  useEffect(() => {
    let vigente = true;
    setCargando(true);
    setError("");
    const parametros = { ...consulta, orden };
    if (sedeId) parametros.sede_id = sedeId;
    adminService.obtenerDashboardVentas(parametros)
      .then((respuesta) => { if (vigente) setDatos(respuesta); })
      .catch((err) => { if (vigente) { setDatos(null); setError(getErrorMessage(err)); } })
      .finally(() => { if (vigente) setCargando(false); });
    return () => { vigente = false; };
  }, [consulta, sedeId, recarga, orden]);

  const aplicar = (event) => {
    event.preventDefault();
    const errores = validarRangoPersonalizado(borrador, hoy);
    setErroresFecha(errores);
    if (Object.keys(errores).length) return;
    setConsulta({ desde: parsearFechaPeruana(borrador.desde), hasta: parsearFechaPeruana(borrador.hasta) });
  };
  const aplicarRapido = (clave) => {
    const rango = rangoRapido(clave, hoy);
    setErroresFecha({});
    setBorrador({ desde: formatearFechaPeruana(rango.desde), hasta: formatearFechaPeruana(rango.hasta) });
    setConsulta(rango);
  };
  const rapidoActivo = RANGOS_RAPIDOS.find((r) => {
    const rango = rangoRapido(r.clave, hoy);
    return rango.desde === consulta.desde && rango.hasta === consulta.hasta;
  })?.clave;
  const resumen = datos?.resumen;
  const actualizarExportacionLarga = (id) => adminService.estadoExportacionVentas(id)
    .then((estado) => setExportacionLarga((anterior) => anterior?.id === id ? estado : anterior))
    .catch((err) => {
      const codigo = err?.response?.data?.codigo;
      setExportacionLarga((anterior) => anterior?.id === id
        ? { ...anterior, estado: codigo === "REPORTE_EXPIRADO" ? "EXPIRADO" : "ERROR", mensaje: getErrorMessage(err) }
        : anterior);
    });

  useEffect(() => {
    if (!exportacionLarga || exportacionLarga.estado !== "PENDIENTE") return undefined;
    const intervalo = window.setInterval(() => actualizarExportacionLarga(exportacionLarga.id), 1000);
    return () => window.clearInterval(intervalo);
  }, [exportacionLarga?.id, exportacionLarga?.estado]);

  useEffect(() => {
    const socket = io(SOCKET_URL, {
      auth: (callback) => callback({ token: useAuthStore.getState().accessToken }),
      transports: ["websocket", "polling"],
    });
    socket.on("connect", () => socket.emit("unirse_reportes_personales", {}));
    socket.on("reporte_exportacion_actualizado", (aviso) => {
      if (aviso?.id) actualizarExportacionLarga(aviso.id);
    });
    return () => socket.disconnect();
  }, []);

  const descargar = async (solicitudId, formato) => {
    const { archivo, nombre } = await adminService.descargarExportacionVentas(solicitudId);
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(archivo);
    enlace.download = nombre || `reporte-ventas.${formato}`;
    document.body.appendChild(enlace);
    enlace.click();
    enlace.remove();
    URL.revokeObjectURL(enlace.href);
  };
  const exportar = async (formato) => {
    const parametros = { ...consulta };
    if (sedeId) parametros.sede_id = sedeId;
    setExportando(formato);
    setError("");
    try {
      if (diasEntre(consulta.desde, consulta.hasta) > 31) {
        const solicitud = await adminService.solicitarExportacionVentas(parametros, formato);
        setExportacionLarga(solicitud);
        return;
      }
      const { archivo, nombre } = await adminService.exportarDashboardVentas(parametros, formato);
      const enlace = document.createElement("a");
      enlace.href = URL.createObjectURL(archivo);
      enlace.download = nombre || `reporte-ventas.${formato}`;
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      URL.revokeObjectURL(enlace.href);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setExportando("");
    }
  };

  const descargarLarga = async () => {
    if (!exportacionLarga) return;
    try {
      setExportando(exportacionLarga.formato);
      await descargar(exportacionLarga.id, exportacionLarga.formato);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setExportando("");
    }
  };

  return (
    <section className={puedeCambiarSede ? "reporte-ventas reporte-super-admin" : "reporte-ventas"} data-pantalla="reportes-ventas">
      <header className="reporte-cabecera">
        <span className="reporte-icono"><ChartNoAxesColumnIncreasing aria-hidden="true" /></span>
        <div>
          {puedeCambiarSede ? <h2>Ventas y reportes</h2> : <h1>Ventas y reportes</h1>}
          <p>Consulta las ventas, los pedidos pagados y las tendencias del periodo.</p>
        </div>
        <svg className="reporte-montanas" viewBox="0 0 350 80" aria-hidden="true" fill="none" stroke="currentColor">
          <path d="M1 74 60 51l27 4 29-23 20 9L195 6l52 35 19-12 36 26 18-1 29 20M72 68l44-36-3 18 14-6m23 22 45-60-8 33 16-12 33 34m12-9 18-23-1 14 13 3m19 17 5-8" />
        </svg>
      </header>
      <form onSubmit={aplicar} className="reporte-filtros" noValidate>
        <h3 className="reporte-filtros-titulo"><ListFilter aria-hidden="true" /> Periodo de análisis</h3>
        <div className="reporte-atajos" role="group" aria-label="Periodos rápidos">
          {RANGOS_RAPIDOS.map((r) => (
            <Button
              key={r.clave} type="button" size="sm" variant={rapidoActivo === r.clave ? "default" : "outline"}
              aria-pressed={rapidoActivo === r.clave} data-testid={r.clave === "30D" ? "ultimo-30" : undefined}
              onClick={() => aplicarRapido(r.clave)} disabled={cargando} className="text-base"
            >
              {r.etiqueta}
            </Button>
          ))}
        </div>
        <div className="reporte-fechas">
          {[["desde", "Desde"], ["hasta", "Hasta"]].map(([campo, rotulo]) => {
            const idError = `reporte-fecha-${campo}-error`;
            const entrada = (
              <input
                className={CONTROL} inputMode="numeric" placeholder="dd/mm/aaaa" maxLength={10} autoComplete="off"
                value={borrador[campo]} aria-invalid={Boolean(erroresFecha[campo])}
                aria-describedby={puedeCambiarSede && erroresFecha[campo] ? idError : undefined}
                onChange={(e) => setBorrador({ ...borrador, [campo]: e.target.value })}
              />
            );
            const errorFecha = erroresFecha[campo] && <span id={idError} className="mt-1 block text-base text-brand-error" role="alert">{erroresFecha[campo]}</span>;

            if (!puedeCambiarSede) {
              return <label key={campo} className="text-base font-semibold">{rotulo} (dd/mm/aaaa){entrada}{errorFecha}</label>;
            }

            return (
              <div className="reporte-fecha" key={campo}>
                <label className="text-base font-semibold">
                  {rotulo}<span className="sr-only"> (dd/mm/aaaa)</span>
                  <span className="reporte-fecha-control"><CalendarDays aria-hidden="true" />{entrada}</span>
                </label>
                {errorFecha}
              </div>
            );
          })}
          {puedeCambiarSede && <label className="reporte-sede text-base font-semibold">Sede<select className={CONTROL} value={sedeId || ""} onChange={(e) => setSedeId(e.target.value ? Number(e.target.value) : null)}><option value="">Todas las sedes</option>{sedes.map((sede) => <option key={sede.id} value={sede.id}>{sede.nombre + (sede.activa ? "" : " (Inactiva)")}</option>)}</select></label>}
        </div>
        <div className="reporte-acciones">
          <Button type="submit" className="reporte-aplicar" disabled={cargando}><ListFilter aria-hidden="true" /> Aplicar</Button>
          <Button type="button" variant="ghost" className="reporte-recargar" aria-label="Recargar reporte" title={puedeCambiarSede ? "Recargar reporte" : undefined} onClick={() => setRecarga((valor) => valor + 1)} disabled={cargando}>
            <RotateCw aria-hidden="true" /> <span>Recargar</span>
          </Button>
          <Button type="button" variant="outline" className="reporte-excel" aria-label={puedeCambiarSede && exportando === "xlsx" ? "Exportando Excel" : "Exportar Excel"} onClick={() => exportar("xlsx")} disabled={!datos || cargando || Boolean(exportando)}>
            <FileSpreadsheet aria-hidden="true" /> {exportando === "xlsx" ? "Exportando..." : puedeCambiarSede ? "Excel" : "Exportar Excel"}
          </Button>
          <Button type="button" variant="outline" className="reporte-pdf" aria-label={puedeCambiarSede && exportando === "pdf" ? "Exportando PDF" : "Exportar PDF"} onClick={() => exportar("pdf")} disabled={!datos || cargando || Boolean(exportando)}>
            <FileText aria-hidden="true" /> {exportando === "pdf" ? "Exportando..." : puedeCambiarSede ? "PDF" : "Exportar PDF"}
          </Button>
        </div>
      </form>
      {exportacionLarga?.estado === "PENDIENTE" && <Alert variant="info" role="status">Generando reporte de {exportacionLarga.formato.toUpperCase()}… estará disponible durante una hora.</Alert>}
      {exportacionLarga?.estado === "LISTO" && <Alert variant="success"><div className="flex flex-wrap items-center justify-between gap-3"><span>El reporte está listo para descargar.</span><Button onClick={descargarLarga} disabled={Boolean(exportando)}><Download className="h-4 w-4" aria-hidden="true" /> Descargar {exportacionLarga.formato.toUpperCase()}</Button></div></Alert>}
      {exportacionLarga?.estado === "ERROR" && <Alert variant="error">{exportacionLarga.mensaje || "No se pudo generar el reporte."}</Alert>}
      {exportacionLarga?.estado === "EXPIRADO" && <Alert variant="error">El reporte expiró después de una hora. Solicítelo nuevamente.</Alert>}
      {error && <Alert variant="error"><div className="flex flex-wrap items-center justify-between gap-3"><span>{error}</span><Button variant="outline" size="sm" onClick={() => setRecarga((valor) => valor + 1)}>Reintentar</Button></div></Alert>}
      {cargando && !datos ? <EsqueletoReporte /> : datos && resumen && (
        <ContenidoReporte datos={datos} cargando={cargando} sedeId={sedeId} puedeCambiarSede={puedeCambiarSede} orden={orden} onOrden={setOrden} />
      )}
    </section>
  );
}
