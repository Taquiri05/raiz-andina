import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, BookOpenCheck, Boxes, ListPlus, CircleCheck, History, PackageX, PackagePlus, Pencil, Plus, Power, PowerOff, RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import { useOutletContext } from "react-router-dom";
import { cartaService } from "@/services/cartaService";
import { getErrorMessage } from "@/services/api";
import { inventarioService } from "@/services/inventarioService";
import { useAlertasInventario } from "@/hooks/useAlertasInventario";
import {
  ETIQUETA_ESTADO_STOCK,
  cantidadConUnidad,
  contarInsumos,
  estadoStock,
  filtrarInsumosPorEstado,
  ordenarInsumos,
  porcentajeNivel,
} from "@/utils/inventario";
import { ModalAgregarInsumos } from "@/components/inventario/ModalAgregarInsumos";
import { ModalDesdeCarta } from "@/components/inventario/ModalDesdeCarta";
import { ModalDesactivarInsumo, ModalInsumo, ModalMovimiento } from "@/components/inventario/ModalesInventario";
import { MovimientosInventario } from "@/components/inventario/MovimientosInventario";
import { RecetaProducto } from "@/components/inventario/RecetaProducto";
import { ModalKardex } from "@/components/inventario/ModalKardex";
import { descargarArchivo, mensajeDeErrorBlob } from "@/utils/descarga";
import { hoyLimaISO, parametrosKardex, parametrosMovimientos, validarRangoPersonalizado } from "@/utils/movimientos";
import { PanelTitulo } from "@/components/admin/PanelTitulo";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { FILTRO_SIN_CATEGORIA, SIN_CATEGORIA, filtrarPorCategoria } from "@/utils/catalogoInsumos";
import { cn } from "@/lib/utils";
import { normalizarTexto } from "@/utils/busqueda";
import "./sede-inventario.css";

const POR_PAGINA = 8;

const VARIANTE_ESTADO = { AGOTADO: "danger", BAJO: "warning", DISPONIBLE: "success" };
const COLOR_BARRA = { AGOTADO: "bg-brand-error", BAJO: "bg-brand-gold", DISPONIBLE: "bg-brand-success" };

function TarjetaInsumo({ insumo, onReponer, onAjustar, onEditar, onMovimientos, onDesactivar, onReactivar, reactivando }) {
  const estado = estadoStock(insumo);
  const nivel = porcentajeNivel(insumo);
  return (
    <Card data-insumo={insumo.nombre} data-stock={insumo.activo ? estado : "DESACTIVADO"} className="inventario-tarjeta">
      <CardContent className="inventario-tarjeta-cuerpo">
        <div className="inventario-tarjeta-cabecera">
          <span className="inventario-insumo-icono"><Boxes aria-hidden="true" /></span>
          <div className="inventario-insumo-datos">
            <h4 title={insumo.nombre} className="min-w-0 break-words font-display text-xl font-extrabold leading-tight text-brand-ink">
              {insumo.nombre}
            </h4>
            <p className="text-sm font-semibold text-brand-muted" data-categoria-insumo>{insumo.categoria || SIN_CATEGORIA}</p>
          </div>
          <Badge variant={insumo.activo ? VARIANTE_ESTADO[estado] : "default"} className="inventario-insumo-estado">{insumo.activo ? ETIQUETA_ESTADO_STOCK[estado] : "Desactivado"}</Badge>
        </div>

        <div className="inventario-existencias">
          <p className="inventario-stock">
            {cantidadConUnidad(insumo.stock_actual, insumo.unidad)} <span>disponibles</span>
          </p>
          <p className="inventario-minimo">Mínimo: {cantidadConUnidad(insumo.stock_minimo, insumo.unidad)}</p>
          <div
            role="progressbar"
            aria-label={`Nivel de stock de ${insumo.nombre}`}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={nivel}
            aria-valuetext={`${nivel} %, ${ETIQUETA_ESTADO_STOCK[estado]}`}
            className="inventario-nivel"
          >
            <div className={cn("h-full rounded-full transition-[width] duration-300", COLOR_BARRA[estado])} style={{ width: `${nivel}%` }} />
          </div>
        </div>

        {!insumo.activo && <p className="text-sm font-semibold text-brand-muted">Insumo desactivado: no se descuenta, no genera alertas y no se ofrece en recetas nuevas.</p>}

        {insumo.activo ? (
          <div className="inventario-acciones">
            <Button variant="orange" className="min-h-11" onClick={() => onReponer(insumo)}>
              <Plus className="h-4 w-4" aria-hidden="true" /> Reponer
            </Button>
            <Button variant="outline" className="min-h-11 border-2" onClick={() => onAjustar(insumo)}>
              <SlidersHorizontal className="h-4 w-4" aria-hidden="true" /> Ajustar
            </Button>
            <Button variant="ghost" className="min-h-11" onClick={() => onEditar(insumo)}>
              <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
            </Button>
            <Button variant="ghost" className="min-h-11" onClick={() => onMovimientos(insumo)}>
              <History className="h-4 w-4" aria-hidden="true" /> Ver movimientos
            </Button>
            <Button variant="ghost" className="inventario-secundaria col-span-2 min-h-11 text-brand-muted" onClick={() => onDesactivar(insumo)} aria-label={`Desactivar ${insumo.nombre}`}>
              <PowerOff className="h-4 w-4" aria-hidden="true" /> Desactivar
            </Button>
          </div>
        ) : (
          <div className="inventario-acciones">
            <Button variant="orange" className="col-span-2 min-h-11" disabled={reactivando} onClick={() => onReactivar(insumo)} aria-label={`Reactivar ${insumo.nombre}`}>
              <Power className="h-4 w-4" aria-hidden="true" /> Reactivar
            </Button>
            <Button variant="ghost" className="min-h-11" onClick={() => onEditar(insumo)}>
              <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
            </Button>
            <Button variant="ghost" className="min-h-11" onClick={() => onMovimientos(insumo)}>
              <History className="h-4 w-4" aria-hidden="true" /> Ver movimientos
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/**
 * /admin/sede/inventario — Inventario de la sede (RF-INV): resumen, insumos con su nivel de stock, recetas por producto
 * y movimientos recientes. Las reglas (descuento por venta, reposición, ajuste) las aplica el servidor.
 */
export default function AdminSedeInventarioPage() {
  const { sedeId } = useOutletContext();
  const [insumos, setInsumos] = useState([]);
  const [productos, setProductos] = useState([]);
  const [movimientos, setMovimientos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [cargandoMov, setCargandoMov] = useState(true);
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");
  const [modal, setModal] = useState(null); // { tipo: "crear" | "editar" | "reponer" | "ajustar", insumo }
  const [busqueda, setBusqueda] = useState("");
  const [filtroEstado, setFiltroEstado] = useState("");
  const [filtroCategoria, setFiltroCategoria] = useState("");
  const [orden, setOrden] = useState("criticos");
  const [reactivando, setReactivando] = useState(false);
  const [filtrosMov, setFiltrosMov] = useState({ periodo: "7D", desde: "", hasta: "", tipo: "", insumo_id: "", codigo: "" });
  const [resumenMov, setResumenMov] = useState(null);
  const [exportando, setExportando] = useState(false);
  const [incluirDesactivados, setIncluirDesactivados] = useState(false);
  const [errorExportar, setErrorExportar] = useState("");
  const hoyISO = hoyLimaISO();
  const [paginaMov, setPaginaMov] = useState(1);
  const { alerta, limpiarAlerta } = useAlertasInventario(sedeId);

  const cargarMovimientos = useCallback(async () => {
    if (!sedeId) return;
    if (filtrosMov.periodo === "PERSONALIZADO" && Object.keys(validarRangoPersonalizado({ desde: filtrosMov.desde, hasta: filtrosMov.hasta }, hoyISO)).length) return;
    setCargandoMov(true);
    try {
      const filtros = { sede_id: sedeId, ...parametrosMovimientos(filtrosMov, hoyISO) };
      const [lista, resumen] = await Promise.all([
        inventarioService.listarMovimientos({ ...filtros, por_pagina: POR_PAGINA, pagina: paginaMov }),
        inventarioService.resumenMovimientos(filtros),
      ]);
      setMovimientos(lista);
      setResumenMov(resumen);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargandoMov(false);
    }
  }, [sedeId, paginaMov, filtrosMov, hoyISO]);

  const cargar = useCallback(async () => {
    setError("");
    try {
      const [listaInsumos, listaProductos] = await Promise.all([
        inventarioService.listarInsumos(sedeId),
        cartaService.getPlatillos({ sede_id: sedeId, activo: true }),
      ]);
      setInsumos(listaInsumos);
      setProductos(listaProductos);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [sedeId]);

  useEffect(() => {
    if (sedeId) cargar();
  }, [sedeId, cargar]);

  useEffect(() => {
    cargarMovimientos();
  }, [cargarMovimientos]);

  const resumen = useMemo(() => contarInsumos(insumos), [insumos]);
  const viendoDesactivados = filtroEstado === "DESACTIVADOS";
  // Sin insumos activos no se dibuja la tabla de filtros: se muestra el estado vacío (salvo al mirar desactivados o todos).
  const sinActivos = resumen.total === 0 && !viendoDesactivados && filtroEstado !== "TODOS";
  const criticos = useMemo(() => ordenarInsumos(insumos.filter((i) => i.activo)).filter((i) => estadoStock(i) !== "DISPONIBLE"), [insumos]);
  const visibles = useMemo(() => {
    const texto = normalizarTexto(busqueda);
    return ordenarInsumos(filtrarPorCategoria(filtrarInsumosPorEstado(insumos, filtroEstado), filtroCategoria), orden).filter((i) => normalizarTexto(i.nombre).includes(texto));
  }, [insumos, busqueda, filtroEstado, filtroCategoria, orden]);
  const categoriasUsadas = useMemo(() => [...new Set(insumos.map((i) => i.categoria).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es")), [insumos]);

  const guardado = async (mensaje) => {
    setModal(null);
    setExito(mensaje);
    setError("");
    setPaginaMov(1);
    await Promise.all([cargar(), cargarMovimientos()]);
  };

  const reactivar = async (insumo) => {
    setReactivando(true);
    setError("");
    try {
      await inventarioService.reactivar(insumo.id);
      await guardado(`Insumo «${insumo.nombre}» reactivado.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setReactivando(false);
    }
  };

  // «Ver movimientos» abre el kardex del insumo (movimientos con saldo después de cada uno y su propio Excel).
  const verMovimientos = (insumo) => setModal({ tipo: "kardex", insumo });

  const exportarExcel = async () => {
    const params = parametrosKardex(filtrosMov, hoyISO, incluirDesactivados);
    if (!params) return;
    setExportando(true);
    setErrorExportar("");
    try {
      const { blob, nombre } = await inventarioService.descargarKardex({ ...params, ...(sedeId ? { sede_id: sedeId } : {}) });
      descargarArchivo(blob, nombre);
    } catch (err) {
      setErrorExportar(await mensajeDeErrorBlob(err, "No se pudo generar el Excel. Inténtalo de nuevo."));
    } finally {
      setExportando(false);
    }
  };

  if (cargando) return <LoadingPage message="Cargando inventario..." />;

  return (
    <div className="sede-inventario" data-pantalla="inventario">
      <PanelTitulo
        className="inventario-titulo"
        titulo="Inventario de la sede"
        acciones={
          insumos.length > 0 && !sinActivos && (
            <div className="inventario-titulo-acciones">
              <Button variant="outline" className="min-h-11 text-base font-bold" onClick={() => setModal({ tipo: "agregar" })}>
                <ListPlus className="h-5 w-5" aria-hidden="true" /> Agregar insumos
              </Button>
              <Button variant="outline" className="min-h-11 border-2 text-base font-bold" onClick={() => setModal({ tipo: "desde-carta" })}>
                <BookOpenCheck className="h-5 w-5" aria-hidden="true" /> Agregar desde la carta
              </Button>
              <Button variant="orange" className="min-h-11 text-base font-bold" onClick={() => setModal({ tipo: "crear" })}>
                <PackagePlus className="h-5 w-5" aria-hidden="true" /> Nuevo insumo
              </Button>
            </div>
          )
        }
      >
        Controla insumos, recetas y movimientos.
      </PanelTitulo>

      <nav className="inventario-accesos" aria-label="Accesos de inventario">
        <a href="#inventario-insumos"><Boxes aria-hidden="true" /> Insumos</a>
        <a href="#inventario-recetas"><BookOpenCheck aria-hidden="true" /> Recetas</a>
        <a href="#inventario-movimientos"><History aria-hidden="true" /> Movimientos</a>
      </nav>

      {error && <Alert variant="error">{error}</Alert>}
      {exito && <Alert variant="success">{exito}</Alert>}
      {alerta && (
        <Alert variant="error">
          <div className="flex items-start justify-between gap-3">
            <span><strong>Alerta de inventario:</strong> {alerta.nombre || "Un pedido pagado quedó sin stock suficiente."}</span>
            <button type="button" onClick={limpiarAlerta} className="min-h-11 underline focus-visible:outline focus-visible:outline-2">Cerrar</button>
          </div>
        </Alert>
      )}

      {insumos.length > 0 && (
        <>
          <ul className="inventario-resumen" aria-label="Resumen del inventario" data-resumen-inventario>
            {[
              { etiqueta: "Insumos activos", valor: resumen.total, icono: Boxes, tono: "activo" },
              { etiqueta: "Con stock bajo", valor: resumen.bajos, icono: AlertTriangle, tono: "bajo" },
              { etiqueta: "Agotados", valor: resumen.agotados, icono: PackageX, tono: "agotado" },
              { etiqueta: "Desactivados", valor: resumen.desactivados, icono: PowerOff, tono: "inactivo" },
            ].map(({ etiqueta, valor, icono: Icono, tono }) => (
              <li key={etiqueta} data-tono={tono}>
                <span className="inventario-resumen-icono"><Icono aria-hidden="true" /></span>
                <div>
                  <p className="font-display text-3xl font-extrabold tabular-nums text-brand-ink">{valor}</p>
                  <p className="text-base font-semibold text-brand-muted">{etiqueta}</p>
                </div>
              </li>
            ))}
          </ul>

          {criticos.length > 0 ? (
            <Alert variant="warning" data-aviso-stock-bajo>
              <p className="font-bold">
                {criticos.length === 1 ? "1 insumo necesita reposición" : `${criticos.length} insumos necesitan reposición`}
              </p>
              <p className="mt-1">
                {criticos.slice(0, 4).map((i) => i.nombre).join(", ")}
                {criticos.length > 4 ? ` y ${criticos.length - 4} más.` : "."}
              </p>
            </Alert>
          ) : resumen.total > 0 && (
            <p className="flex items-center gap-2 text-base font-semibold text-brand-success">
              <CircleCheck className="h-5 w-5" aria-hidden="true" /> Todos los insumos están por encima de su mínimo.
            </p>
          )}
        </>
      )}

      <section id="inventario-insumos" aria-labelledby="insumos-heading" className="inventario-seccion" tabIndex={-1}>
        <div className="inventario-seccion-cabecera">
          <h3 id="insumos-heading" className="flex items-center gap-2 font-display text-2xl font-extrabold text-brand-ink">
            <Boxes className="h-6 w-6 text-brand-orange" aria-hidden="true" /> Insumos
          </h3>
          {insumos.length > 0 && !sinActivos && (
            <Button variant="outline" className="min-h-11 border-2 text-base font-bold" aria-pressed={viendoDesactivados} onClick={() => setFiltroEstado(viendoDesactivados ? "" : "DESACTIVADOS")} data-ver-desactivados>
              {viendoDesactivados ? "Ver activos" : `Ver desactivados${resumen.desactivados ? ` (${resumen.desactivados})` : ""}`}
            </Button>
          )}
        </div>

        {sinActivos ? (
          <EmptyState
            icon={PackagePlus}
            title="No tienes insumos activos"
            description="Registra un insumo para controlar su stock y armar las recetas, o revisa los que desactivaste."
            action={
              <div className="flex flex-wrap justify-center gap-2">
                <Button variant="orange" className="min-h-12 text-base font-bold" onClick={() => setModal({ tipo: "crear" })}>Nuevo insumo</Button>
                {resumen.desactivados > 0 && (
                  <Button variant="outline" className="min-h-12 border-2 text-base font-bold" onClick={() => setFiltroEstado("DESACTIVADOS")}>Ver desactivados</Button>
                )}
                <Button variant="outline" className="min-h-12 border-2 text-base font-bold" onClick={() => setModal({ tipo: "agregar" })}>Agregar insumos</Button>
                <Button variant="outline" className="min-h-12 border-2 text-base font-bold" onClick={() => setModal({ tipo: "desde-carta" })}>Agregar desde la carta</Button>
              </div>
            }
          />
        ) : (
          <>
            <div className="inventario-filtros">
              <label className="inventario-filtro-buscar">
                Buscar insumo
                <span className="inventario-busqueda">
                  <Search aria-hidden="true" />
                  <input type="search" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Ej. pollo, arroz" />
                </span>
              </label>
              <label className="block text-base font-semibold text-brand-ink">
                Estado
                <Select className="mt-1 min-h-11 text-base" value={filtroEstado} onChange={(e) => setFiltroEstado(e.target.value)}>
                  <option value="">Activos</option>
                  <option value="DISPONIBLE">Disponible</option>
                  <option value="BAJO">Stock bajo</option>
                  <option value="AGOTADO">Agotado</option>
                  <option value="DESACTIVADOS">Desactivados</option>
                  <option value="TODOS">Todos</option>
                </Select>
              </label>
              <label className="block text-base font-semibold text-brand-ink">
                Categoría
                <Select className="mt-1 min-h-11 text-base" value={filtroCategoria} onChange={(e) => setFiltroCategoria(e.target.value)}>
                  <option value="">Todas</option>
                  {categoriasUsadas.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                  <option value={FILTRO_SIN_CATEGORIA}>{SIN_CATEGORIA}</option>
                </Select>
              </label>
              <label className="block text-base font-semibold text-brand-ink">
                Ordenar
                <Select className="mt-1 min-h-11 text-base" value={orden} onChange={(e) => setOrden(e.target.value)}>
                  <option value="criticos">Primero los críticos</option>
                  <option value="nombre">Nombre (A–Z)</option>
                </Select>
              </label>
            </div>

            {visibles.length === 0 ? (
              <EmptyState icon={RotateCcw} title={filtroEstado === "DESACTIVADOS" ? "No hay insumos desactivados" : "Ningún insumo coincide"} description={filtroEstado === "DESACTIVADOS" ? "Los insumos que desactives aparecerán aquí para poder reactivarlos." : "Prueba con otro nombre o quita el filtro de estado."} />
            ) : (
              <div className="inventario-insumos-grilla">
                {visibles.map((insumo) => (
                  <TarjetaInsumo
                    key={insumo.id}
                    insumo={insumo}
                    onReponer={(i) => setModal({ tipo: "reponer", insumo: i })}
                    onAjustar={(i) => setModal({ tipo: "ajustar", insumo: i })}
                    onEditar={(i) => setModal({ tipo: "editar", insumo: i })}
                    onMovimientos={verMovimientos}
                    onDesactivar={(i) => setModal({ tipo: "desactivar", insumo: i })}
                    onReactivar={reactivar}
                    reactivando={reactivando}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </section>

      <RecetaProducto productos={productos} insumos={insumos} onCambio={cargar} />

      <MovimientosInventario
        datos={movimientos}
        resumen={resumenMov}
        cargando={cargandoMov}
        insumos={insumos}
        filtros={filtrosMov}
        hoyISO={hoyISO}
        onFiltros={(f) => { setFiltrosMov(f); setPaginaMov(1); }}
        onPagina={setPaginaMov}
        onExportar={exportarExcel}
        exportando={exportando}
        errorExportar={errorExportar}
        incluirDesactivados={incluirDesactivados}
        onIncluirDesactivados={setIncluirDesactivados}
      />

      {(modal?.tipo === "crear" || modal?.tipo === "editar") && (
        <ModalInsumo sedeId={sedeId} insumo={modal.tipo === "editar" ? modal.insumo : null} onCerrar={() => setModal(null)} onGuardado={guardado} />
      )}
      {modal?.tipo === "kardex" && <ModalKardex insumo={modal.insumo} sedeId={sedeId} hoyISO={hoyISO} onCerrar={() => setModal(null)} />}
      {modal?.tipo === "agregar" && <ModalAgregarInsumos sedeId={sedeId} insumos={insumos} onCerrar={() => setModal(null)} onGuardado={guardado} />}
      {modal?.tipo === "desde-carta" && <ModalDesdeCarta sedeId={sedeId} onCerrar={() => setModal(null)} onGuardado={guardado} />}
      {modal?.tipo === "desactivar" && (
        <ModalDesactivarInsumo insumo={modal.insumo} productos={productos} onCerrar={() => setModal(null)} onGuardado={guardado} />
      )}
      {(modal?.tipo === "reponer" || modal?.tipo === "ajustar") && (
        <ModalMovimiento tipo={modal.tipo} insumo={modal.insumo} onCerrar={() => setModal(null)} onGuardado={guardado} />
      )}
    </div>
  );
}
