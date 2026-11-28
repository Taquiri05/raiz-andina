import { useCallback, useEffect, useRef, useState } from "react";
import { Award, Crown, Database, Gem, Layers, Save, Ticket, Trophy } from "lucide-react";
import { fidelizacionService } from "@/services/fidelizacionService";
import { getErrorMessage } from "@/services/api";
import { Modal } from "@/components/admin/AdminCards";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { FormField } from "@/components/ui/Label";
import { Select } from "@/components/ui/Select";
import { Alert, LoadingPage } from "@/components/ui/Spinner";
import { CatalogoFidelizacion, NIVELES_ETIQUETA, ResumenFidelizacion } from "@/components/fidelizacion/FidelizacionAdminContenido";
import { SuperAdminTitulo } from "./SuperAdminTitulo";
import "./super-admin-fidelizacion.css";

const VACIO = {
  nombre: "", puntos_requeridos: "", tipo_descuento: "MONTO", valor: "",
  monto_minimo_pedido: "0", vigencia_dias: "30", nivel_minimo: "BRONCE",
};

const CAMPOS_NIVELES = [
  ["puntos_por_sol", "Puntos por cada S/ 1.00", Database],
  ["nivel_plata_min", "Puntos para nivel Plata", Trophy],
  ["nivel_oro_min", "Puntos para nivel Oro", Crown],
  ["multiplicador_plata", "Multiplicador Plata", Ticket],
  ["multiplicador_oro", "Multiplicador Oro", Gem],
];

const valoresComoTexto = (valores) => Object.fromEntries(Object.entries(valores).map(([clave, valor]) => [clave, String(valor)]));

/**
 * /super-admin/fidelizacion — Programa de fidelización (HU-43, RF-FID-05):
 * umbrales y multiplicadores de nivel, y catálogo de cupones canjeables.
 */
export default function SuperAdminFidelizacionPage() {
  const [catalogo, setCatalogo] = useState([]);
  const [niveles, setNiveles] = useState(null);
  const [borradorNiveles, setBorradorNiveles] = useState({});
  const [cargando, setCargando] = useState(true);
  const [errorCarga, setErrorCarga] = useState("");
  const [avisoCatalogo, setAvisoCatalogo] = useState(null);
  const [exitoNiveles, setExitoNiveles] = useState("");
  const [guardandoNiveles, setGuardandoNiveles] = useState(false);
  const [errorNiveles, setErrorNiveles] = useState("");
  const [modal, setModal] = useState(null); // { id?: number }
  const [formulario, setFormulario] = useState(VACIO);
  const [errorModal, setErrorModal] = useState("");
  const [guardandoItem, setGuardandoItem] = useState(false);
  const [filtro, setFiltro] = useState("activos");
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());
  const filtrosRef = useRef(null);

  const cargar = useCallback(async () => {
    setCargando(true);
    setErrorCarga("");
    try {
      const [items, config] = await Promise.all([
        fidelizacionService.catalogoAdmin(),
        fidelizacionService.niveles(),
      ]);
      setCatalogo(items);
      setNiveles(config);
      setBorradorNiveles(valoresComoTexto(config));
    } catch (err) {
      setErrorCarga(getErrorMessage(err));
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
    setExitoNiveles("");
    try {
      const datos = Object.fromEntries(Object.entries(borradorNiveles).map(([k, v]) => [k, Number(v)]));
      const guardado = await fidelizacionService.guardarNiveles(datos);
      setNiveles(guardado);
      setBorradorNiveles(valoresComoTexto(guardado));
      setExitoNiveles("Niveles actualizados. Se aplican a los clientes con la próxima tarea diaria.");
    } catch (err) {
      setErrorNiveles(getErrorMessage(err));
    } finally {
      setGuardandoNiveles(false);
    }
  };

  const abrirModal = (item = null) => {
    setErrorModal("");
    setAvisoCatalogo(null);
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
      const item = modal.id ? await fidelizacionService.editarItem(modal.id, datos) : await fidelizacionService.crearItem(datos);
      setCatalogo((actual) => modal.id ? actual.map((cupon) => cupon.id === item.id ? item : cupon) : [...actual, item]);
      if (!modal.id && filtro === "inactivos") setFiltro("activos");
      setModal(null);
      setAvisoCatalogo({ variante: "success", texto: modal.id ? "Cupón actualizado." : "Cupón creado." });
    } catch (err) {
      setErrorModal(getErrorMessage(err));
    } finally {
      setGuardandoItem(false);
    }
  };

  const alternarEstado = async (item, boton) => {
    setAvisoCatalogo(null);
    setIdsEnVuelo((actual) => new Set(actual).add(item.id));
    try {
      const actualizado = await fidelizacionService.cambiarEstadoItem(item.id, !item.activo);
      const filtroActivo = filtrosRef.current?.querySelector("[aria-pressed='true']");
      if (filtroActivo?.dataset.filtro === (item.activo ? "activos" : "inactivos") &&
          (document.activeElement === boton || document.activeElement === document.body)) {
        filtroActivo.focus();
      }
      setCatalogo((actual) => actual.map((cupon) => cupon.id === actualizado.id ? actualizado : cupon));
      setAvisoCatalogo({ variante: "success", texto: `«${actualizado.nombre}» ${actualizado.activo ? "activado" : "desactivado"}.` });
    } catch (err) {
      setAvisoCatalogo({ variante: "error", texto: getErrorMessage(err) });
    } finally {
      setIdsEnVuelo((actual) => {
        const restantes = new Set(actual);
        restantes.delete(item.id);
        return restantes;
      });
    }
  };

  const campo = (clave) => ({
    value: formulario[clave],
    onChange: (e) => setFormulario((f) => ({ ...f, [clave]: e.target.value })),
  });

  return (
    <div className="super-admin-fidelizacion" data-pantalla="fidelizacion-admin">
      <SuperAdminTitulo
        titulo="Programa de fidelización"
        descripcion="Define los niveles y los cupones que los clientes pueden canjear con sus puntos."
        icono={Award}
      />

      {cargando && <LoadingPage message="Cargando el programa de fidelización…" />}
      {errorCarga && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{errorCarga}</span>
            <Button size="sm" variant="outline" className="fidelizacion-secundario" onClick={cargar}>Reintentar</Button>
          </div>
        </Alert>
      )}
      {niveles && (
        <>
          <ResumenFidelizacion niveles={niveles} totalCupones={catalogo.length} />
          <section aria-labelledby="niveles-title" className="fidelizacion-panel fidelizacion-niveles">
            <header className="fidelizacion-panel-cabecera">
              <div className="fidelizacion-panel-titulo">
                <span className="fidelizacion-emblema" aria-hidden="true"><Layers /></span>
                <div>
                  <h3 id="niveles-title">Niveles y multiplicadores</h3>
                  <p>Configura la acumulación de puntos y los multiplicadores por nivel.</p>
                </div>
              </div>
            </header>
            <div className="fidelizacion-niveles-cuerpo">
              <form onSubmit={guardarNiveles} className="fidelizacion-niveles-formulario">
                <fieldset className="fidelizacion-niveles-campos" disabled={guardandoNiveles}>
                  <legend className="sr-only">Configuración de niveles</legend>
                  {CAMPOS_NIVELES.map(([clave, etiqueta, Icono]) => (
                    <FormField key={clave} label={<><Icono aria-hidden="true" /> {etiqueta}</>}>
                      <Input
                        name={clave} type="number" step="any" inputMode="decimal" required
                        value={borradorNiveles[clave] ?? ""}
                        onChange={(e) => setBorradorNiveles((b) => ({ ...b, [clave]: e.target.value }))}
                      />
                    </FormField>
                  ))}
                </fieldset>
                {errorNiveles && <Alert variant="error">{errorNiveles}</Alert>}
                {exitoNiveles && <Alert variant="success">{exitoNiveles}</Alert>}
                <Button type="submit" variant="orange" className="fidelizacion-primario" disabled={guardandoNiveles}>
                  <Save aria-hidden="true" className="h-5 w-5" /> {guardandoNiveles ? "Guardando…" : "Guardar niveles"}
                </Button>
              </form>
              <img className="fidelizacion-ilustracion" src="/images/fidelizacion-premios.webp" width="640" height="640" alt="" />
            </div>
          </section>

          <CatalogoFidelizacion
            catalogo={catalogo} filtro={filtro} onFiltrar={setFiltro} filtrosRef={filtrosRef} idsEnVuelo={idsEnVuelo}
            onNuevo={() => abrirModal()} onEditar={abrirModal} onAlternar={alternarEstado}
            aviso={avisoCatalogo && <Alert variant={avisoCatalogo.variante}>{avisoCatalogo.texto}</Alert>}
          />
        </>
      )}

      <Modal open={Boolean(modal)} onClose={() => { if (!guardandoItem) setModal(null); }} title={modal?.id ? "Editar cupón" : "Nuevo cupón"}>
        <form onSubmit={guardarItem} className="fidelizacion-modal">
          <fieldset className="fidelizacion-modal-campos" disabled={guardandoItem}>
            <legend className="sr-only">Datos del cupón</legend>
            <FormField label="Nombre" required>
              <Input name="nombre" maxLength={80} required {...campo("nombre")} />
            </FormField>
            <FormField label="Puntos requeridos" required>
              <Input name="puntos_requeridos" type="number" min="1" inputMode="numeric" required {...campo("puntos_requeridos")} />
            </FormField>
            <FormField label="Tipo de descuento" required>
              <Select name="tipo_descuento" required {...campo("tipo_descuento")}>
                <option value="MONTO">Monto fijo (S/)</option>
                <option value="PORCENTAJE">Porcentaje (%)</option>
              </Select>
            </FormField>
            <FormField label="Valor del descuento" required>
              <Input name="valor" type="number" step="0.01" min="0.01" inputMode="decimal" required {...campo("valor")} />
            </FormField>
            <FormField label="Pedido mínimo (S/)">
              <Input name="monto_minimo_pedido" type="number" step="0.01" min="0" inputMode="decimal" {...campo("monto_minimo_pedido")} />
            </FormField>
            <FormField label="Vigencia en días desde el canje" required>
              <Input name="vigencia_dias" type="number" min="1" inputMode="numeric" required {...campo("vigencia_dias")} />
            </FormField>
            <FormField label="Nivel mínimo">
              <Select name="nivel_minimo" {...campo("nivel_minimo")}>
                {Object.entries(NIVELES_ETIQUETA).map(([valor, etiqueta]) => <option key={valor} value={valor}>{etiqueta}</option>)}
              </Select>
            </FormField>
          </fieldset>
          {errorModal && <Alert variant="error">{errorModal}</Alert>}
          <div className="fidelizacion-modal-acciones">
            <Button type="button" variant="outline" className="fidelizacion-secundario" disabled={guardandoItem} onClick={() => setModal(null)}>Cancelar</Button>
            <Button type="submit" variant="orange" className="fidelizacion-primario" disabled={guardandoItem}>
              {guardandoItem ? "Guardando…" : modal?.id ? "Guardar cambios" : "Crear cupón"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
