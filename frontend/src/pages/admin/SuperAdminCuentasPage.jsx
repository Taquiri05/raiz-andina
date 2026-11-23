import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, SearchX } from "lucide-react";
import { usuarioService } from "@/services/usuarioService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Alert } from "@/components/ui/Spinner";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { EsqueletoCuentas, FiltrosCuentas, ID_PANEL_CUENTAS, ResumenCuentas, idPestana } from "@/components/cuentas/ResumenYFiltros";
import { TablaCuentas, TarjetasCuentas } from "@/components/cuentas/ListadoCuentas";
import {
  ModalCambiarSede, ModalEstadoCuenta, ModalFormularioCuenta, ModalRestablecer,
} from "@/components/cuentas/ModalesCuentas";
import {
  FILTROS_CUENTAS_VACIOS, contarPorEstado, filtrarCuentas, mensajeVacioCuentas, resumirCuentas, soloPersonal,
} from "@/utils/cuentas";

/** Tabla en escritorio y tarjetas en móvil/tablet; solo se dibuja una de las dos. */
function useEsEscritorio() {
  const consulta = "(min-width: 1024px)";
  const [escritorio, setEscritorio] = useState(() => (typeof window === "undefined" || !window.matchMedia ? true : window.matchMedia(consulta).matches));
  useEffect(() => {
    if (!window.matchMedia) return undefined;
    const lista = window.matchMedia(consulta);
    const alCambiar = (e) => setEscritorio(e.matches);
    lista.addEventListener("change", alCambiar);
    return () => lista.removeEventListener("change", alCambiar);
  }, []);
  return escritorio;
}

/**
 * /super-admin/usuarios — Cuentas de personal (RF-AUT-08, HU-05): resumen, filtros y pestañas, tabla o tarjetas con menú
 * «⋯» (editar, cambiar de sede, restablecer contraseña, activar/desactivar) y formularios en diálogos accesibles.
 * Solo el SUPER_ADMIN llega aquí (App.jsx) y el backend lo exige en cada endpoint.
 */
function PaginaCuentas() {
  const escritorio = useEsEscritorio();
  const [cuentas, setCuentas] = useState([]);
  const [sedes, setSedes] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [errorCarga, setErrorCarga] = useState("");
  const [filtros, setFiltros] = useState(FILTROS_CUENTAS_VACIOS);
  const [accion, setAccion] = useState(null); // { tipo: "crear" | "editar" | "sede" | "desactivar" | "activar" | "restablecer", cuenta }
  const [mensaje, setMensaje] = useState(null); // { variante, texto }

  const cargar = useCallback(async () => {
    try {
      const [usuarios, sedesData] = await Promise.all([usuarioService.listar(), sedeService.listarAdmin()]);
      setCuentas(soloPersonal(usuarios));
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

  const sedesActivas = useMemo(() => sedes.filter((s) => s.activa), [sedes]);
  const resumen = useMemo(() => resumirCuentas(cuentas), [cuentas]);
  const conteo = useMemo(() => contarPorEstado(cuentas), [cuentas]);
  const visibles = useMemo(() => filtrarCuentas(cuentas, filtros), [cuentas, filtros]);

  const cerrar = () => setAccion(null);
  const terminar = async (variante, texto) => {
    cerrar();
    setMensaje({ variante, texto });
    await cargar();
  };
  const alAccion = (tipo, cuenta) => {
    setMensaje(null);
    setAccion({ tipo, cuenta });
  };

  const guardarCuenta = async (datos) => {
    if (accion.tipo === "crear") {
      const creada = await usuarioService.crear(datos);
      await terminar("success", `Se creó la cuenta de ${creada.nombre}.`);
    } else {
      const editada = await usuarioService.actualizar(accion.cuenta.id, datos);
      await terminar("success", `Se guardaron los cambios de ${editada.nombre}.`);
    }
  };

  const cambiarSede = async (sedeId, confirmarSinAdmin) => {
    const { cuenta } = accion;
    await usuarioService.cambiarSede(cuenta.id, sedeId, confirmarSinAdmin);
    const destino = sedes.find((s) => s.id === sedeId)?.nombre || "la nueva sede";
    await terminar("success", `${cuenta.nombre} ahora pertenece a ${destino}. Se cerró su sesión.`);
  };

  const cambiarEstado = async (confirmarSinAdmin) => {
    const { cuenta, tipo } = accion;
    const activar = tipo === "activar";
    await usuarioService.cambiarEstado(cuenta.id, activar, confirmarSinAdmin);
    await terminar("success", activar ? `Se activó la cuenta de ${cuenta.nombre}.` : `Se desactivó la cuenta de ${cuenta.nombre}.`);
  };

  const restablecer = async () => {
    const { cuenta } = accion;
    const resultado = await usuarioService.restablecerPassword(cuenta.id);
    await terminar(resultado.enviado ? "success" : "warning", resultado.mensaje);
  };

  const Listado = escritorio ? TablaCuentas : TarjetasCuentas;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-2xl font-bold text-brand-brick">Cuentas de personal</h2>
        <Button
          variant="orange" className="min-h-11 whitespace-nowrap text-base max-sm:w-full"
          onClick={() => alAccion("crear", null)} disabled={cargando || sedesActivas.length === 0}
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Nueva cuenta
        </Button>
      </div>

      <div aria-live="polite">{mensaje && <Alert variant={mensaje.variante} className="mb-4" data-mensaje-cuentas>{mensaje.texto}</Alert>}</div>
      {errorCarga && (
        <Alert variant="error" className="mb-4">
          <p>{errorCarga}</p>
          <Button variant="outline" size="sm" className="mt-2 text-base" onClick={() => { setCargando(true); cargar(); }}>Reintentar</Button>
        </Alert>
      )}

      {cargando ? (
        <EsqueletoCuentas />
      ) : (
        <>
          <ResumenCuentas resumen={resumen} />
          <FiltrosCuentas filtros={filtros} onCambiar={setFiltros} sedesActivas={sedesActivas} conteo={conteo} />
          <div role="tabpanel" id={ID_PANEL_CUENTAS} aria-labelledby={idPestana(filtros.estado)} tabIndex={-1}>
            {visibles.length === 0 ? (
              <div className="flex flex-col items-center gap-3 py-12 text-center" data-vacio-cuentas>
                <SearchX className="h-10 w-10 text-brand-accent" aria-hidden="true" />
                <p className="text-lg text-brand-muted">{mensajeVacioCuentas({ total: cuentas.length, filtros })}</p>
              </div>
            ) : (
              <>
                <p className="sr-only" role="status">{visibles.length} {visibles.length === 1 ? "cuenta" : "cuentas"} en la lista.</p>
                <Listado cuentas={visibles} sedes={sedes} onAccion={alAccion} />
              </>
            )}
          </div>
        </>
      )}

      {(accion?.tipo === "crear" || accion?.tipo === "editar") && (
        <ModalFormularioCuenta
          modo={accion.tipo} cuenta={accion.cuenta} sedesActivas={sedesActivas} onGuardar={guardarCuenta} onCancelar={cerrar}
        />
      )}
      {accion?.tipo === "sede" && (
        <ModalCambiarSede cuenta={accion.cuenta} sedesActivas={sedesActivas} onConfirmar={cambiarSede} onCancelar={cerrar} />
      )}
      {(accion?.tipo === "desactivar" || accion?.tipo === "activar") && (
        <ModalEstadoCuenta cuenta={accion.cuenta} activar={accion.tipo === "activar"} onConfirmar={cambiarEstado} onCancelar={cerrar} />
      )}
      {accion?.tipo === "restablecer" && <ModalRestablecer cuenta={accion.cuenta} onConfirmar={restablecer} onCancelar={cerrar} />}
    </div>
  );
}

export default function SuperAdminCuentasPage() {
  return (
    <ErrorBoundary>
      <PaginaCuentas />
    </ErrorBoundary>
  );
}
