import { useEffect, useState } from "react";
import { inventarioService } from "@/services/inventarioService";
import { getErrorMessage } from "@/services/api";
import { UNIDADES_INSUMO, cantidadConUnidad, numeroInsumo, productosQueUsan, simboloUnidad } from "@/utils/inventario";
import { Modal } from "@/components/admin/AdminCards";
import { CampoCosto } from "@/components/inventario/CampoCosto";
import { costoParaApi, errorCosto } from "@/utils/costos";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/Label";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Alert, Spinner } from "@/components/ui/Spinner";

const CAMPO = "min-h-12 text-base";
const FORM = "space-y-5 [&_input]:text-base [&_label]:text-base [&_select]:text-base";

const esNumero = (texto) => String(texto).trim() !== "" && Number.isFinite(Number(texto));

/** Alta y edición de un insumo. Con `insumo` se edita (el stock solo cambia con Reponer o Ajustar). */
export function ModalInsumo({ sedeId, insumo, onCerrar, onGuardado }) {
  const editando = Boolean(insumo);
  // El servidor también lo exige: con movimientos registrados la unidad ya no cambia (el historial perdería sentido).
  const unidadBloqueada = editando && Boolean(insumo.tiene_movimientos);
  const [valores, setValores] = useState({
    nombre: insumo?.nombre ?? "",
    unidad: insumo?.unidad ?? "KG",
    stock_actual: "",
    stock_minimo: insumo ? String(insumo.stock_minimo) : "",
    costo: "",
    activo: insumo?.activo ?? true,
    categoria: insumo?.categoria ?? "",
  });
  const [errores, setErrores] = useState({});
  const [errorGeneral, setErrorGeneral] = useState("");
  const [guardando, setGuardando] = useState(false);
  const [categorias, setCategorias] = useState([]);

  // Las categorías salen del catálogo del servidor (única fuente), no de una lista duplicada aquí.
  useEffect(() => {
    let vigente = true;
    inventarioService.catalogo().then((d) => vigente && setCategorias(d.categorias.map((c) => c.nombre))).catch(() => {});
    return () => {
      vigente = false;
    };
  }, []);

  const cambiar = (campo) => (e) => {
    setValores((v) => ({ ...v, [campo]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
    setErrores((prev) => ({ ...prev, [campo]: undefined }));
  };

  const validar = () => {
    const nuevos = {};
    const nombre = valores.nombre.trim();
    if (nombre.length < 2) nuevos.nombre = "Escribe el nombre del insumo (mínimo 2 letras).";
    else if (nombre.length > 80) nuevos.nombre = "El nombre admite hasta 80 caracteres.";
    if (!editando) {
      if (!esNumero(valores.stock_actual)) nuevos.stock_actual = "Indica el stock inicial (puede ser 0).";
      else if (Number(valores.stock_actual) < 0) nuevos.stock_actual = "El stock no puede ser negativo.";
      if (errorCosto(valores.costo)) nuevos.costo = errorCosto(valores.costo);
    }
    if (!esNumero(valores.stock_minimo)) nuevos.stock_minimo = "Indica el stock mínimo (puede ser 0).";
    else if (Number(valores.stock_minimo) < 0) nuevos.stock_minimo = "El stock mínimo no puede ser negativo.";
    return nuevos;
  };

  const enviar = async (e) => {
    e.preventDefault();
    const nuevos = validar();
    setErrores(nuevos);
    if (Object.keys(nuevos).length) return;
    setGuardando(true);
    setErrorGeneral("");
    try {
      if (editando) {
        await inventarioService.actualizarInsumo(insumo.id, {
          nombre: valores.nombre.trim(),
          ...(unidadBloqueada ? {} : { unidad: valores.unidad }),
          stock_minimo: valores.stock_minimo,
          activo: valores.activo,
          categoria: valores.categoria || null,
        });
        onGuardado(`Insumo «${valores.nombre.trim()}» actualizado.`);
      } else {
        await inventarioService.crearInsumo({
          nombre: valores.nombre.trim(),
          unidad: valores.unidad,
          stock_actual: valores.stock_actual,
          stock_minimo: valores.stock_minimo,
          ...(costoParaApi(valores.costo) ? { costo_unitario: costoParaApi(valores.costo) } : {}),
          ...(valores.categoria ? { categoria: valores.categoria } : {}),
          sede_id: sedeId,
        });
        onGuardado("Insumo registrado correctamente.");
      }
    } catch (err) {
      setErrorGeneral(getErrorMessage(err));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Modal open onClose={() => !guardando && onCerrar()} title={editando ? `Editar ${insumo.nombre}` : "Nuevo insumo"}>
      <form onSubmit={enviar} noValidate className={FORM}>
        {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
        <FormField label="Nombre" required error={errores.nombre}>
          <Input name="nombre" className={CAMPO} value={valores.nombre} onChange={cambiar("nombre")} maxLength={80} error={errores.nombre} />
        </FormField>
        <FormField label="Unidad" required>
          <Select name="unidad" className={CAMPO} value={valores.unidad} onChange={cambiar("unidad")} disabled={unidadBloqueada} aria-describedby={unidadBloqueada ? "unidad-bloqueada" : undefined}>
            {UNIDADES_INSUMO.map((u) => (
              <option key={u.valor} value={u.valor}>{u.etiqueta}</option>
            ))}
          </Select>
        </FormField>
        {/* Fuera de FormField: este exige un único hijo (Children.only) y con dos hijos la pantalla se caía. */}
        {unidadBloqueada && (
          <p id="unidad-bloqueada" className="-mt-3 text-sm font-semibold text-brand-muted" data-unidad-bloqueada>
            No se puede cambiar la unidad porque ya tiene movimientos
          </p>
        )}
        <FormField label="Categoría">
          <Select name="categoria" className={CAMPO} value={valores.categoria} onChange={cambiar("categoria")}>
            <option value="">Sin categoría</option>
            {(categorias.includes(valores.categoria) || !valores.categoria ? categorias : [...categorias, valores.categoria]).map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </Select>
        </FormField>
        {!editando && (
          <FormField label="Stock inicial" required error={errores.stock_actual}>
            <Input name="stock_actual" type="number" inputMode="decimal" min="0" step="0.001" className={CAMPO} value={valores.stock_actual} onChange={cambiar("stock_actual")} error={errores.stock_actual} />
          </FormField>
        )}
        {!editando && <CampoCosto valor={valores.costo} onCambio={(v) => { setValores((p) => ({ ...p, costo: v })); setErrores((p) => ({ ...p, costo: undefined })); }} error={errores.costo} />}
        <FormField label="Stock mínimo" required error={errores.stock_minimo}>
          <Input name="stock_minimo" type="number" inputMode="decimal" min="0" step="0.001" className={CAMPO} value={valores.stock_minimo} onChange={cambiar("stock_minimo")} error={errores.stock_minimo} />
        </FormField>
        <p className="-mt-3 text-sm text-brand-muted">Cuando el stock llegue a este valor el insumo se marca como «Stock bajo».</p>
        {editando && (
          <label className="flex min-h-11 cursor-pointer items-center gap-3 text-base font-semibold text-brand-ink">
            <input type="checkbox" className="h-5 w-5" checked={valores.activo} onChange={cambiar("activo")} />
            Insumo activo (disponible para recetas)
          </label>
        )}
        <Button type="submit" variant="orange" className="min-h-12 w-full text-base font-bold" disabled={guardando}>
          {guardando ? <Spinner size="sm" /> : editando ? "Guardar cambios" : "Registrar insumo"}
        </Button>
      </form>
    </Modal>
  );
}

/**
 * Confirma desactivar un insumo. No borra nada: conserva stock, movimientos y recetas. Avisa qué productos lo usan en su
 * receta y cuánto stock queda; mientras está desactivado no se descuenta ni genera alertas.
 */
export function ModalDesactivarInsumo({ insumo, productos, onCerrar, onGuardado }) {
  const [usos, setUsos] = useState(null); // null = revisando recetas
  const [errorUsos, setErrorUsos] = useState(false);
  const [errorGeneral, setErrorGeneral] = useState("");
  const [guardando, setGuardando] = useState(false);
  const stock = Number(insumo.stock_actual);

  useEffect(() => {
    let vigente = true;
    Promise.allSettled(productos.map((p) => inventarioService.obtenerReceta(p.id))).then((resultados) => {
      if (!vigente) return;
      const recetas = [];
      resultados.forEach((r, i) => {
        if (r.status === "fulfilled") recetas.push({ producto: productos[i], ingredientes: r.value.ingredientes });
      });
      setErrorUsos(resultados.some((r) => r.status === "rejected"));
      setUsos(productosQueUsan(insumo.id, recetas));
    });
    return () => {
      vigente = false;
    };
  }, [insumo.id, productos]);

  const desactivar = async () => {
    setGuardando(true);
    setErrorGeneral("");
    try {
      await inventarioService.actualizarInsumo(insumo.id, { activo: false });
      onGuardado(`Insumo «${insumo.nombre}» desactivado. Sus datos y movimientos se conservan.`);
    } catch (err) {
      setErrorGeneral(getErrorMessage(err));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Modal open onClose={() => !guardando && onCerrar()} title={`Desactivar ${insumo.nombre}`}>
      <div className="space-y-4" data-confirmar-desactivar>
        {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
        <p className="text-base text-brand-ink">
          Dejará de aparecer en la lista principal y no se podrá usar en recetas nuevas. No se borra nada: podrás reactivarlo cuando quieras.
        </p>
        {usos === null ? (
          <p className="flex items-center gap-2 text-base text-brand-muted"><Spinner size="sm" /> Revisando recetas…</p>
        ) : (
          <>
            {usos.length > 0 && (
              <Alert variant="warning">
                <p className="font-bold">Está en la receta de {usos.length === 1 ? "1 producto" : `${usos.length} productos`}:</p>
                <ul className="mt-1 list-disc pl-5">
                  {usos.map((p) => <li key={p.id}>{p.nombre}</li>)}
                </ul>
                <p className="mt-1">Mientras esté desactivado no se descontará de esas ventas ni dejará agotados esos platos.</p>
              </Alert>
            )}
            {errorUsos && <Alert variant="warning">No se pudieron revisar todas las recetas; la lista de productos puede estar incompleta.</Alert>}
          </>
        )}
        {stock > 0 && (
          <Alert variant="info">Aún quedan {cantidadConUnidad(stock, insumo.unidad)} en stock. Se conservan, pero no generarán alertas mientras esté desactivado.</Alert>
        )}
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button type="button" variant="orange" className="min-h-12 flex-1 font-bold" disabled={guardando || usos === null} onClick={desactivar}>
            {guardando ? <Spinner size="sm" /> : "Sí, desactivar"}
          </Button>
          <Button type="button" variant="outline" className="min-h-12 flex-1 border-2" disabled={guardando} onClick={onCerrar}>
            Cancelar
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/**
 * Reponer (suma al stock) o ajustar (fija el stock tras un conteo). Muestra la vista previa del stock resultante; el ajuste,
 * que reemplaza el valor, pide una confirmación con el antes y el después.
 */
export function ModalMovimiento({ tipo, insumo, onCerrar, onGuardado }) {
  const reponer = tipo === "reponer";
  const [cantidad, setCantidad] = useState("");
  const [motivo, setMotivo] = useState("");
  const [errores, setErrores] = useState({});
  const [errorGeneral, setErrorGeneral] = useState("");
  const [confirmando, setConfirmando] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [costo, setCosto] = useState("");

  const stock = Number(insumo.stock_actual);
  const numero = esNumero(cantidad) ? Number(cantidad) : null;
  const resultante = numero === null ? null : reponer ? stock + numero : numero;
  const unidad = insumo.unidad;

  const validar = () => {
    const nuevos = {};
    if (numero === null) nuevos.cantidad = reponer ? "Indica cuánto vas a reponer." : "Indica el stock real contado.";
    else if (reponer && numero <= 0) nuevos.cantidad = "La cantidad a reponer debe ser mayor que 0.";
    else if (!reponer && numero < 0) nuevos.cantidad = "El stock no puede ser negativo.";
    if (reponer && errorCosto(costo)) nuevos.costo = errorCosto(costo);
    if (!reponer && motivo.trim().length < 3) nuevos.motivo = "Escribe el motivo del ajuste (mínimo 3 letras).";
    return nuevos;
  };

  const guardar = async () => {
    setGuardando(true);
    setErrorGeneral("");
    try {
      if (reponer) await inventarioService.reponer(insumo.id, { cantidad, ...(motivo.trim() ? { motivo: motivo.trim() } : {}), ...(costoParaApi(costo) ? { costo_unitario: costoParaApi(costo) } : {}) });
      else await inventarioService.ajustar(insumo.id, { stock_actual: cantidad, motivo: motivo.trim() });
      onGuardado("Stock actualizado y movimiento registrado.");
    } catch (err) {
      setConfirmando(false);
      setErrorGeneral(getErrorMessage(err));
    } finally {
      setGuardando(false);
    }
  };

  const enviar = (e) => {
    e.preventDefault();
    const nuevos = validar();
    setErrores(nuevos);
    if (Object.keys(nuevos).length) return;
    if (reponer) guardar();
    else setConfirmando(true);
  };

  return (
    <Modal open onClose={() => !guardando && onCerrar()} title={`${reponer ? "Reponer" : "Ajustar"} ${insumo.nombre}`}>
      <form onSubmit={enviar} noValidate className={FORM}>
        {errorGeneral && <Alert variant="error">{errorGeneral}</Alert>}
        <p className="rounded-lg bg-brand-cream px-3 py-2 text-base font-medium text-brand-ink">
          Stock actual: <strong>{cantidadConUnidad(stock, unidad)}</strong>
        </p>
        <FormField label={reponer ? "Cantidad a reponer" : "Stock resultante"} required error={errores.cantidad}>
          <Input
            name={reponer ? "cantidad" : "stock_actual"}
            type="number"
            inputMode="decimal"
            min={reponer ? "0.001" : "0"}
            step="0.001"
            className={CAMPO}
            value={cantidad}
            onChange={(e) => { setCantidad(e.target.value); setErrores((p) => ({ ...p, cantidad: undefined })); }}
            error={errores.cantidad}
            disabled={confirmando}
          />
        </FormField>
        {reponer && <CampoCosto valor={costo} onCambio={(v) => { setCosto(v); setErrores((p) => ({ ...p, costo: undefined })); }} error={errores.costo} deshabilitado={confirmando} nombre={insumo.nombre} />}
        <FormField label="Motivo" required={!reponer} error={errores.motivo}>
          <Input
            name="motivo"
            className={CAMPO}
            maxLength="200"
            value={motivo}
            onChange={(e) => { setMotivo(e.target.value); setErrores((p) => ({ ...p, motivo: undefined })); }}
            error={errores.motivo}
            disabled={confirmando}
          />
        </FormField>
        {resultante !== null && (
          <p className="text-base font-semibold text-brand-ink" data-vista-previa-stock>
            Quedará en <span className="font-display text-xl font-extrabold tabular-nums text-brand-orange">{numeroInsumo(resultante)} {simboloUnidad(unidad, resultante)}</span>
            <span className="text-brand-muted"> (hoy {numeroInsumo(stock)})</span>
          </p>
        )}

        {confirmando ? (
          <div className="space-y-3 rounded-xl border-2 border-brand-error bg-brand-surface p-4" data-confirmar-ajuste>
            <p className="text-base font-semibold text-brand-ink">
              Vas a cambiar el stock de {insumo.nombre} de {cantidadConUnidad(stock, unidad)} a {cantidadConUnidad(resultante, unidad)}. Quedará registrado como ajuste.
            </p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Button type="button" variant="orange" className="min-h-12 flex-1" disabled={guardando} onClick={guardar}>
                {guardando ? <Spinner size="sm" /> : "Sí, ajustar el stock"}
              </Button>
              <Button type="button" variant="outline" className="min-h-12 flex-1 border-2" disabled={guardando} onClick={() => setConfirmando(false)}>
                Volver
              </Button>
            </div>
          </div>
        ) : (
          <Button type="submit" variant="orange" className="min-h-12 w-full text-base font-bold" disabled={guardando}>
            {guardando ? <Spinner size="sm" /> : "Guardar movimiento"}
          </Button>
        )}
      </form>
    </Modal>
  );
}
