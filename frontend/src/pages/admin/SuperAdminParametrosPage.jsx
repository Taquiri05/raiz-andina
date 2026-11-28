import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { SearchX, SlidersHorizontal } from "lucide-react";
import { adminService } from "@/services/adminService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Spinner";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import {
  BarraParametros, EsqueletoParametros, SeccionParametros, idPanelGrupo, idPestanaGrupo, idTituloGrupo,
} from "@/components/parametros/SeccionesParametros";
import { ModalEditarParametro } from "@/components/parametros/ModalEditarParametro";
import { ResumenParametros } from "@/components/parametros/ResumenParametros";
import { SuperAdminTitulo } from "./SuperAdminTitulo";
import {
  agruparParametros, columnasDeGrupo, filtrarParametros, guardarPestana, leerPestanaGuardada, pestanasDeGrupos, resolverPestana,
  resumenCambio, resumirParametros, textoResultados,
} from "@/utils/parametros";
import "./super-admin-parametros.css";

/** Ancho de la ventana (solo interesa si llega a 1280 px: dos columnas en los grupos grandes). */
function useAnchoVentana() {
  const [ancho, setAncho] = useState(() => (typeof window === "undefined" ? 0 : window.innerWidth));
  useEffect(() => {
    const alCambiar = () => setAncho(window.innerWidth);
    window.addEventListener("resize", alCambiar);
    return () => window.removeEventListener("resize", alCambiar);
  }, []);
  return ancho;
}

/**
 * /super-admin/parametros — Parámetros del sistema (RF-ADM-06, HU-52): secciones por grupo, filas con descripción y valor,
 * edición en un diálogo con rango, valor por defecto y confirmación «Antes → Después». El cambio aplica en la siguiente
 * operación sin reiniciar (el backend lee `parametros` de MySQL cada vez). Fidelización es de solo lectura aquí.
 */
function PaginaParametros() {
  const [parametros, setParametros] = useState([]);
  const [sedes, setSedes] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [errorCarga, setErrorCarga] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [elegida, setElegida] = useState(() => leerPestanaGuardada());
  const ancho = useAnchoVentana();
  const enfocarTitulo = useRef(false);
  const [editando, setEditando] = useState(null);
  const [mensaje, setMensaje] = useState("");
  const [idResaltado, setIdResaltado] = useState(null);

  const cargar = useCallback(async () => {
    try {
      const [params, sedesData] = await Promise.all([adminService.listarParametros(), sedeService.listarAdmin()]);
      setParametros(params);
      setSedes(sedesData);
      setErrorCarga("");
    } catch (err) {
      setErrorCarga(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const nombreDeSede = (sedeId) => sedes.find((s) => s.id === sedeId)?.nombre ?? `Sede ${sedeId}`;
  const pestanas = useMemo(() => pestanasDeGrupos(parametros), [parametros]);
  const resumen = useMemo(() => resumirParametros(parametros), [parametros]);
  const activa = resolverPestana(elegida, pestanas);
  const buscando = busqueda.trim() !== "";
  const encontrados = useMemo(() => filtrarParametros(parametros, busqueda), [parametros, busqueda]);
  const grupos = useMemo(
    () => (buscando ? agruparParametros(encontrados) : agruparParametros(parametros).filter((g) => g.id === activa)),
    [buscando, encontrados, parametros, activa]
  );

  const elegirPestana = (id, { enfocarContenido = true } = {}) => {
    enfocarTitulo.current = enfocarContenido && id !== activa;
    setElegida(id);
    guardarPestana(id);
  };

  // Al cambiar de pestaña: la vista vuelve al inicio de la lista y el foco pasa al título del grupo.
  useEffect(() => {
    if (!enfocarTitulo.current) return;
    enfocarTitulo.current = false;
    const titulo = grupos[0] && document.getElementById(idTituloGrupo(grupos[0].icono));
    titulo?.closest("[data-seccion]")?.scrollIntoView({ block: "start" });
    titulo?.focus({ preventScroll: true });
  }, [activa, grupos]);

  const abrirEdicion = (p) => { setMensaje(""); setEditando(p); };

  const guardar = async (valor) => {
    const actual = editando;
    const { antes, despues } = resumenCambio(actual, valor);
    await adminService.actualizarParametro(actual.id, valor);
    setEditando(null);
    setMensaje(`Parámetro actualizado: «${actual.nombre}». Antes: ${antes} → Después: ${despues}.`);
    setIdResaltado(actual.id);
    setTimeout(() => setIdResaltado((id) => (id === actual.id ? null : id)), 4000);
    await cargar();
  };

  return (
    <div className="super-admin-parametros">
      <SuperAdminTitulo
        titulo="Parámetros del sistema"
        descripcion="Los cambios se aplican en la siguiente operación, sin reiniciar el sistema."
        icono={SlidersHorizontal}
      />

      {!cargando && (!errorCarga || parametros.length > 0) && <ResumenParametros resumen={resumen} categorias={pestanas.length} />}

      <BarraParametros
        busqueda={busqueda} onBuscar={setBusqueda} pestanas={pestanas} activa={activa} onElegir={elegirPestana}
        deshabilitado={cargando || parametros.length === 0}
      />

      <div aria-live="polite">{mensaje && <Alert variant="success" className="mb-4" data-mensaje-parametros>{mensaje}</Alert>}</div>
      {errorCarga && (
        <Alert variant="error" className="mb-4">
          <p>{errorCarga}</p>
          <Button variant="outline" size="sm" className="parametros-secundario mt-2 text-base" onClick={() => { setCargando(true); cargar(); }}>Reintentar</Button>
        </Alert>
      )}

      {cargando ? (
        <EsqueletoParametros />
      ) : parametros.length === 0 ? (
        !errorCarga && <p className="py-12 text-center text-lg text-brand-muted">Todavía no hay parámetros configurados.</p>
      ) : buscando && encontrados.length === 0 ? (
        <div className="flex flex-col items-center gap-3 py-12 text-center" data-vacio-parametros>
          <SearchX className="h-10 w-10 text-brand-accent" aria-hidden="true" />
          <p className="text-lg text-brand-muted">Ningún parámetro coincide con «{busqueda}».</p>
        </div>
      ) : (
        <div className="space-y-6">
          {buscando && <p role="status" aria-live="polite" data-resultados className="text-base font-semibold text-brand-ink">{textoResultados(encontrados.length)}</p>}
          {buscando ? (
            grupos.map((grupo) => (
              <SeccionParametros
                key={grupo.id} grupo={grupo} nombreDeSede={nombreDeSede} idResaltado={idResaltado} busqueda={busqueda.trim()}
                columnas={columnasDeGrupo(grupo.parametros.length, ancho)} onEditar={abrirEdicion}
              />
            ))
          ) : (
            <div role="tabpanel" id={idPanelGrupo} aria-labelledby={idPestanaGrupo(activa)} tabIndex={0}>
              {grupos.map((grupo) => (
                <SeccionParametros
                  key={grupo.id} grupo={grupo} nombreDeSede={nombreDeSede} idResaltado={idResaltado}
                  columnas={columnasDeGrupo(grupo.parametros.length, ancho)} onEditar={abrirEdicion}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {editando && <ModalEditarParametro parametro={editando} onGuardar={guardar} onCancelar={() => setEditando(null)} />}
    </div>
  );
}

export default function SuperAdminParametrosPage() {
  return (
    <ErrorBoundary>
      <PaginaParametros />
    </ErrorBoundary>
  );
}
