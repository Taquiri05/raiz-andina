import { useCallback, useEffect, useState } from "react";
import { Pencil, Plus, Power } from "lucide-react";
import { fidelizacionService } from "@/services/fidelizacionService";
import { getErrorMessage } from "@/services/api";
import { formatearPrecio } from "@/utils/formatters";
import { Modal } from "@/components/admin/AdminCards";
import { InterruptorInactivos } from "@/components/admin/InterruptorInactivos";
import { separarInactivos } from "@/utils/inactivos";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/Label";
import { Select } from "@/components/ui/Select";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";

const NIVELES_ETIQUETA = { BRONCE: "Bronce", PLATA: "Plata", ORO: "Oro" };
const VACIO = {
  nombre: "", puntos_requeridos: "", tipo_descuento: "MONTO", valor: "",
  monto_minimo_pedido: "0", vigencia_dias: "30", nivel_minimo: "BRONCE",
};

function descuento(item) {
  return item.tipo_descuento === "PORCENTAJE" ? `${item.valor}%` : formatearPrecio(item.valor);
}

/**
 * /super-admin/fidelizacion — Programa de fidelización (HU-43, RF-FID-05):
 * umbrales y multiplicadores de nivel, y catálogo de cupones canjeables.
 */
export default function SuperAdminFidelizacionPage() {
  const [catalogo, setCatalogo] = useState([]);
  const [niveles, setNiveles] = useState(null);
  const [borradorNiveles, setBorradorNiveles] = useState({});
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");
  const [guardandoNiveles, setGuardandoNiveles] = useState(false);
  const [errorNiveles, setErrorNiveles] = useState("");
  const [modal, setModal] = useState(null); // { id?: number }
  const [formulario, setFormulario] = useState(VACIO);
  const [errorModal, setErrorModal] = useState("");
  const [guardandoItem, setGuardandoItem] = useState(false);
  const [verInactivos, setVerInactivos] = useState(false);
  const { visibles, inactivos } = separarInactivos(catalogo, (item) => item.activo, verInactivos);

  const cargar = useCallback(async () => {
    try {
      const [items, config] = await Promise.all([
        fidelizacionService.catalogoAdmin(),
        fidelizacionService.niveles(),
      ]);
      setCatalogo(items);
      setNiveles(config);
      setBorradorNiveles(Object.fromEntries(Object.entries(config).map(([k, v]) => [k, String(v)])));
      setError("");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const guardarNiveles = async (evento) => {
    evento.preventDefault();
    setGuardandoNiveles(true);
    setErrorNiveles("");
    setExito("");
    try {
      const datos = Object.fromEntries(Object.entries(borradorNiveles).map(([k, v]) => [k, Number(v)]));
      const guardado = await fidelizacionService.guardarNiveles(datos);
      setNiveles(guardado);
      setBorradorNiveles(Object.fromEntries(Object.entries(guardado).map(([k, v]) => [k, String(v)])));
      setExito("Niveles actualizados. Se aplican a los clientes con la próxima tarea diaria.");
    } catch (err) {
      setErrorNiveles(getErrorMessage(err));
    } finally {
      setGuardandoNiveles(false);
    }
  };

  const abrirModal = (item = null) => {
    setErrorModal("");
    setFormulario(
      item
        ? {
            nombre: item.nombre, puntos_requeridos: String(item.puntos_requeridos),
            tipo_descuento: item.tipo_descuento, valor: String(item.valor),
            monto_minimo_pedido: String(item.monto_minimo_pedido), vigencia_dias: String(item.vigencia_dias),
            nivel_minimo: item.nivel_minimo,
          }
        : VACIO
    );
    setModal({ id: item?.id });
  };

  const guardarItem = async (evento) => {
    evento.preventDefault();
    setGuardandoItem(true);
    setErrorModal("");
    const datos = {
      ...formulario,
      puntos_requeridos: Number(formulario.puntos_requeridos),
      valor: Number(formulario.valor),
      monto_minimo_pedido: Number(formulario.monto_minimo_pedido || 0),
      vigencia_dias: Number(formulario.vigencia_dias),
    };
    try {
      if (modal.id) await fidelizacionService.editarItem(modal.id, datos);
      else await fidelizacionService.crearItem(datos);
      setModal(null);
      setExito(modal.id ? "Cupón actualizado." : "Cupón creado.");
      await cargar();
    } catch (err) {
      setErrorModal(getErrorMessage(err));
    } finally {
      setGuardandoItem(false);
    }
  };

  const alternarEstado = async (item) => {
    setError("");
    setExito("");
    try {
      await fidelizacionService.cambiarEstadoItem(item.id, !item.activo);
      setExito(item.activo ? `«${item.nombre}» desactivado.` : `«${item.nombre}» activado.`);
      await cargar();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const campo = (clave) => ({
    value: formulario[clave],
    onChange: (e) => setFormulario((f) => ({ ...f, [clave]: e.target.value })),
  });

  if (cargando) return <LoadingPage message="Cargando el programa de fidelización..." />;

  return (
    <div className="w-full space-y-8" data-pantalla="fidelizacion-admin">
      <div>
        <h2 className="font-display text-xl font-bold text-brand-brick">Programa de fidelización</h2>
        <p className="text-sm text-brand-muted">Define los niveles y los cupones que los clientes pueden canjear con sus puntos.</p>
      </div>

      {error && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{error}</span>
            <Button size="sm" variant="outline" onClick={cargar}>Reintentar</Button>
          </div>
        </Alert>
      )}
      {exito && <Alert variant="success">{exito}</Alert>}

      {niveles && (
        <section aria-labelledby="niveles-title" className="space-y-3">
          <h3 id="niveles-title" className="font-semibold text-brand-brick">Niveles y multiplicadores</h3>
          <form onSubmit={guardarNiveles} className="space-y-4 rounded-xl border border-brand-line bg-brand-surface p-4 shadow-card">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {[
                ["puntos_por_sol", "Puntos por cada S/ 1.00"],
                ["nivel_plata_min", "Puntos para nivel Plata"],
                ["nivel_oro_min", "Puntos para nivel Oro"],
                ["multiplicador_plata", "Multiplicador Plata"],
                ["multiplicador_oro", "Multiplicador Oro"],
              ].map(([clave, etiqueta]) => (
                <FormField key={clave} label={etiqueta}>
                  <Input
                    name={clave}
                    type="number"
                    step="any"
                    inputMode="decimal"
                    value={borradorNiveles[clave] ?? ""}
                    onChange={(e) => setBorradorNiveles((b) => ({ ...b, [clave]: e.target.value }))}
                  />
                </FormField>
              ))}
            </div>
            {errorNiveles && <Alert variant="error">{errorNiveles}</Alert>}
            <Button type="submit" variant="orange" disabled={guardandoNiveles}>
              {guardandoNiveles ? "Guardando…" : "Guardar niveles"}
            </Button>
          </form>
        </section>
      )}

      <section aria-labelledby="catalogo-title" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 id="catalogo-title" className="font-semibold text-brand-brick">Catálogo de cupones</h3>
          <Button variant="orange" size="sm" onClick={() => abrirModal()}>
            <Plus className="h-4 w-4" aria-hidden="true" /> Nuevo cupón
          </Button>
        </div>
        <InterruptorInactivos genero="m" inactivos={inactivos} activo={verInactivos} onCambiar={setVerInactivos} />
        {visibles.length === 0 ? (
          <EmptyState
            title={catalogo.length === 0 ? "El catálogo está vacío" : "No hay cupones activos"}
            description={
              catalogo.length === 0
                ? "Crea el primer cupón para que los clientes puedan canjear sus puntos."
                : "Todos los cupones están inactivos. Usa «Ver inactivos» para verlos o crea uno nuevo."
            }
          />
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2">
            {visibles.map((item) => (
              <li key={item.id} data-catalogo-admin={item.nombre}>
                <Card className="h-full min-w-0">
                  <CardContent className="space-y-2 pt-5">
                    <div className="flex items-start justify-between gap-2">
                      <p className="min-w-0 font-semibold text-brand-brick">{item.nombre}</p>
                      <Badge variant={item.activo ? "success" : "default"} className={item.activo ? "" : "border border-brand-line bg-brand-surface text-brand-ink"}>{item.activo ? "Activo" : "Inactivo"}</Badge>
                    </div>
                    <p className="text-sm text-brand-ink">
                      {descuento(item)} de descuento · {item.puntos_requeridos} puntos
                    </p>
                    <p className="text-sm text-brand-muted">
                      Nivel mínimo {NIVELES_ETIQUETA[item.nivel_minimo]} · vigencia {item.vigencia_dias} días
                      {item.monto_minimo_pedido > 0 ? ` · pedido mínimo ${formatearPrecio(item.monto_minimo_pedido)}` : ""}
                    </p>
                    <div className="flex flex-wrap gap-2 pt-1">
                      <Button size="sm" variant="outline" onClick={() => abrirModal(item)}>
                        <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => alternarEstado(item)}>
                        <Power className="h-4 w-4" aria-hidden="true" /> {item.activo ? "Desactivar" : "Activar"}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </li>
            ))}
          </ul>
        )}
      </section>

      <Modal open={Boolean(modal)} onClose={() => setModal(null)} title={modal?.id ? "Editar cupón" : "Nuevo cupón"}>
        <form onSubmit={guardarItem} className="space-y-4">
          <FormField label="Nombre" required>
            <Input name="nombre" maxLength={80} required {...campo("nombre")} />
          </FormField>
          <FormField label="Puntos requeridos" required>
            <Input name="puntos_requeridos" type="number" min="1" required {...campo("puntos_requeridos")} />
          </FormField>
          <FormField label="Tipo de descuento" required>
            <Select name="tipo_descuento" {...campo("tipo_descuento")}>
              <option value="MONTO">Monto fijo (S/)</option>
              <option value="PORCENTAJE">Porcentaje (%)</option>
            </Select>
          </FormField>
          <FormField label="Valor del descuento" required>
            <Input name="valor" type="number" step="0.01" min="0.01" required {...campo("valor")} />
          </FormField>
          <FormField label="Pedido mínimo (S/)">
            <Input name="monto_minimo_pedido" type="number" step="0.01" min="0" {...campo("monto_minimo_pedido")} />
          </FormField>
          <FormField label="Vigencia en días desde el canje" required>
            <Input name="vigencia_dias" type="number" min="1" required {...campo("vigencia_dias")} />
          </FormField>
          <FormField label="Nivel mínimo">
            <Select name="nivel_minimo" {...campo("nivel_minimo")}>
              <option value="BRONCE">Bronce</option>
              <option value="PLATA">Plata</option>
              <option value="ORO">Oro</option>
            </Select>
          </FormField>
          {errorModal && <Alert variant="error">{errorModal}</Alert>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setModal(null)}>Cancelar</Button>
            <Button type="submit" variant="orange" disabled={guardandoItem}>
              {guardandoItem ? "Guardando…" : modal?.id ? "Guardar cambios" : "Crear cupón"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
