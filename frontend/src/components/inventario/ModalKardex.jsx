import { useCallback, useEffect, useState } from "react";
import { FileSpreadsheet } from "lucide-react";
import { inventarioService } from "@/services/inventarioService";
import { getErrorMessage } from "@/services/api";
import { cantidadConUnidad } from "@/utils/inventario";
import { descargarArchivo, mensajeDeErrorBlob } from "@/utils/descarga";
import { parametrosKardex, parametrosMovimientos, validarRangoPersonalizado } from "@/utils/movimientos";
import { Modal } from "@/components/admin/AdminCards";
import { Paginador } from "@/components/admin/Paginador";
import { FiltroPeriodo } from "@/components/inventario/MovimientosInventario";
import { ListaMovimientos } from "@/components/inventario/ListaMovimientos";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, LoadingPage, Spinner } from "@/components/ui/Spinner";
import { ClipboardList } from "lucide-react";

const POR_PAGINA = 10;

/**
 * Kardex de un insumo: sus movimientos con el saldo después de cada uno (y su valor si hay costos), por periodo,
 * con su propio botón «Exportar kardex» (Excel solo de este insumo).
 */
export function ModalKardex({ insumo, sedeId, hoyISO, onCerrar }) {
  const [filtros, setFiltros] = useState({ periodo: "30D", desde: "", hasta: "", tipo: "", insumo_id: String(insumo.id), codigo: "" });
  const [pagina, setPagina] = useState(1);
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [exportando, setExportando] = useState(false);

  const rangoInvalido = filtros.periodo === "PERSONALIZADO" && Object.keys(validarRangoPersonalizado({ desde: filtros.desde, hasta: filtros.hasta }, hoyISO)).length > 0;

  const cargar = useCallback(async () => {
    if (rangoInvalido) return;
    setCargando(true);
    setError("");
    try {
      const params = { ...parametrosMovimientos(filtros, hoyISO), por_pagina: POR_PAGINA, pagina, ...(sedeId ? { sede_id: sedeId } : {}) };
      setDatos(await inventarioService.listarMovimientos(params));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [filtros, hoyISO, pagina, rangoInvalido, sedeId]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const cambiarFiltros = (nuevos) => {
    setPagina(1); // cambiar un filtro siempre vuelve a la primera página
    setFiltros(nuevos);
  };

  const exportar = async () => {
    const params = parametrosKardex(filtros, hoyISO);
    if (!params) return;
    setExportando(true);
    setError("");
    try {
      const { blob, nombre } = await inventarioService.descargarKardex({ ...params, insumo_id: insumo.id });
      descargarArchivo(blob, nombre);
    } catch (err) {
      setError(await mensajeDeErrorBlob(err, "No se pudo generar el Excel. Inténtalo de nuevo."));
    } finally {
      setExportando(false);
    }
  };

  const hayCostos = (datos?.items || []).some((m) => m.saldo_valorizado !== null && m.saldo_valorizado !== undefined);
  const items = (datos?.items || []).map((m) => ({ ...m, unidad: m.unidad || insumo.unidad }));

  return (
    <Modal open onClose={onCerrar} title={`Kardex de ${insumo.nombre}`} ancho="max-w-5xl">
      <div className="space-y-4" data-kardex-insumo={insumo.nombre}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="rounded-lg bg-brand-cream px-3 py-2 text-base font-medium text-brand-ink">
            Stock actual: <strong>{cantidadConUnidad(insumo.stock_actual, insumo.unidad)}</strong>
          </p>
          <Button variant="outline" className="min-h-11 border-2 text-base font-bold" onClick={exportar} disabled={exportando || rangoInvalido} data-exportar-kardex>
            {exportando ? <Spinner size="sm" /> : <FileSpreadsheet className="h-5 w-5" aria-hidden="true" />} Exportar kardex
          </Button>
        </div>
        {error && <Alert variant="error">{error}</Alert>}
        <div className="grid gap-3 sm:grid-cols-3">
          <FiltroPeriodo filtros={filtros} onFiltros={cambiarFiltros} hoyISO={hoyISO} />
        </div>
        {cargando && !datos ? (
          <LoadingPage message="Cargando kardex…" />
        ) : !datos || datos.items.length === 0 ? (
          <EmptyState icon={ClipboardList} title="Sin movimientos en este periodo" description="Prueba con otro periodo para ver más historial de este insumo." />
        ) : (
          <div aria-busy={cargando}>
            <ListaMovimientos items={items} hoyISO={hoyISO} mostrarInsumo={false} mostrarCosto={hayCostos} etiqueta={`Kardex de ${insumo.nombre}`} />
            <Paginador total={datos.total} page={datos.pagina} pages={datos.paginas} onChange={setPagina} cargando={cargando} etiqueta="movimientos" />
          </div>
        )}
      </div>
    </Modal>
  );
}
