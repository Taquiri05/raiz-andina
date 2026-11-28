import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, ChefHat, ClipboardList, Clock3, ConciergeBell, Flame, Home, LayoutDashboard, LogOut, Radio, Search, WifiOff } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { authService } from "@/services/authService";
import { useTableroCocina } from "@/hooks/useTableroCocina";
import { ColumnaKds } from "@/components/cocina/ColumnaKds";
import { COLUMNAS_KDS, ROLES } from "@/utils/constants";
import { esPedidoAntiguoKds } from "@/utils/tiempoKds";
import { Spinner } from "@/components/ui/Spinner";
import { formatearNombre } from "@/utils/nombres";
import { normalizarTexto } from "@/utils/busqueda";
import "./tablero-cocina.css";

/**
 * /cocina — Tablero de cocina en tiempo real (RF-KDS-01 a 05, HU-31/32).
 *
 * Pantalla pensada para mirarse de reojo bajo presión: fondo oscuro de alto
 * contraste (no la marca clara del resto del sitio), tipografía grande y
 * columnas fijas. Cocina y Administrador de Sede comparten este mismo
 * tablero (ver App.jsx); marcar "Entregado" es RF-KDS-06, y vive en el panel
 * de Administrador de Sede (Paso 13, /admin/sede/pedidos) — de ahí el enlace
 * visible solo para ese rol, nunca para COCINA.
 */
export default function TableroCocinaPage() {
  const navigate = useNavigate();
  const { usuario, refreshToken, logout } = useAuthStore();
  const { pedidos, cargando, error, conectado, avanzarPedido } = useTableroCocina();
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());
  const [filtroEstado, setFiltroEstado] = useState("TODOS");
  const [busqueda, setBusqueda] = useState("");

  const handleAvanzar = async (pedido, siguienteEstado) => {
    setIdsEnVuelo((prev) => new Set(prev).add(pedido.id));
    try {
      await avanzarPedido(pedido, siguienteEstado);
    } finally {
      setIdsEnVuelo((prev) => {
        const copia = new Set(prev);
        copia.delete(pedido.id);
        return copia;
      });
    }
  };

  const activos = pedidos.filter((pedido) => !esPedidoAntiguoKds(pedido));
  const contar = (estado) => activos.filter((pedido) => pedido.estado === estado).length;
  const resumen = [
    { estado: "TODOS", etiqueta: "Pedidos activos", Icono: ClipboardList, valor: activos.length },
    { estado: "RECIBIDO", etiqueta: "Pendientes", Icono: Clock3, valor: contar("RECIBIDO") },
    { estado: "EN_PREPARACION", etiqueta: "En preparación", Icono: Flame, valor: contar("EN_PREPARACION") },
    { estado: "LISTO", etiqueta: "Listos", Icono: ConciergeBell, valor: contar("LISTO") },
  ];
  const consulta = normalizarTexto(busqueda);
  const pedidosVisibles = consulta ? pedidos.filter((pedido) =>
    normalizarTexto(pedido.codigo).includes(consulta)
    || pedido.items.some((item) => normalizarTexto(item.nombre_producto).includes(consulta))
  ) : pedidos;
  const columnasVisibles = COLUMNAS_KDS.filter((columna) =>
    filtroEstado === "TODOS" || columna.estado === filtroEstado
  );

  const handleLogout = async () => {
    try {
      await authService.logout(refreshToken);
    } catch {
      /* token ya inválido/expirado: igual cerramos sesión localmente */
    }
    logout();
    navigate("/login");
  };

  return (
    <div className="tema-cocina kds-tablero">
      <header className="kds-cabecera">
        <div className="kds-barra">
          <div className="kds-marca">
            <img src="/brand/logo-116.png" alt="" width="116" height="116" />
            <span><strong>Raíz Andina</strong><small>Cocina ayacuchana</small></span>
          </div>
          <div className="kds-barra-acciones">
            <span className="kds-conexion" role="status" data-conectado={conectado}>
              {conectado ? <Radio aria-hidden="true" /> : <WifiOff aria-hidden="true" />}
              {conectado ? "En vivo" : "Reconectando…"}
            </span>
            {usuario?.rol === ROLES.ADMIN_SEDE && (
              <button type="button" className="kds-enlace kds-enlace-panel" onClick={() => navigate("/admin/sede")}>
                <LayoutDashboard aria-hidden="true" /> Panel de sede
              </button>
            )}
            <button type="button" className="kds-enlace" onClick={() => navigate("/")}>
              <Home aria-hidden="true" /> Inicio
            </button>
            <button type="button" className="kds-enlace" onClick={handleLogout}>
              <LogOut aria-hidden="true" /> Salir
            </button>
          </div>
        </div>

        <div className="kds-cabecera-tablero">
          <div className="kds-titulo">
            <ChefHat aria-hidden="true" />
            <div>
              <h1>Tablero de cocina</h1>
              <p>
                Conectado como <strong>{formatearNombre(usuario?.nombre)}</strong>
                {usuario?.sede_id && <> · Sede {usuario.sede_id}</>}
              </p>
            </div>
          </div>
          <ul className="kds-resumen" aria-label="Resumen de pedidos" data-resumen-kds>
            {resumen.map(({ estado, etiqueta, Icono, valor }) => (
              <li key={estado} data-kds-estado={estado}>
                <Icono aria-hidden="true" />
                <div><span>{etiqueta}</span><strong>{valor}</strong></div>
              </li>
            ))}
          </ul>
        </div>
      </header>

      <main className="kds-contenido">
        {error && (
          <div className="kds-error" role="alert">
            <AlertTriangle aria-hidden="true" />
            {error}
          </div>
        )}
        <div className="kds-herramientas">
          <div className="kds-filtros" role="group" aria-label="Filtrar por estado">
            {resumen.map(({ estado, etiqueta, valor }) => (
              <button
                key={estado}
                type="button"
                data-kds-estado={estado}
                aria-pressed={filtroEstado === estado}
                onClick={() => setFiltroEstado(estado)}
              >
                {estado === "TODOS" ? "Todos" : etiqueta} <span>{valor}</span>
              </button>
            ))}
          </div>
          <label className="kds-busqueda">
            <Search aria-hidden="true" />
            <span className="sr-only">Buscar pedido o platillo</span>
            <input
              type="search"
              value={busqueda}
              placeholder="Buscar pedido o platillo…"
              onChange={(evento) => setBusqueda(evento.target.value)}
            />
          </label>
        </div>

        {cargando ? (
          <div className="flex items-center justify-center py-24" role="status" aria-label="Cargando pedidos">
            <Spinner size="lg" className="border-[var(--kds-texto)] border-t-transparent" />
          </div>
        ) : (
          <div className="kds-columnas" data-filtro={filtroEstado}>
            {columnasVisibles.map((columna) => (
              <ColumnaKds
                key={columna.estado}
                columna={columna}
                pedidos={pedidosVisibles.filter((p) => p.estado === columna.estado)}
                onAvanzar={handleAvanzar}
                idsEnVuelo={idsEnVuelo}
                buscando={Boolean(consulta)}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
