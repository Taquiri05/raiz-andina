import { useState } from "react";
import { BellRing, ChefHat, Clock, ConciergeBell, Eye, Search, ShoppingBag } from "lucide-react";
import { Link, useOutletContext } from "react-router-dom";
import { formatearHora12 } from "@/utils/fechaHora";
import { normalizarTexto } from "@/utils/busqueda";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Paginador } from "@/components/admin/Paginador";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PanelTitulo } from "@/components/admin/PanelTitulo";
import "./sede-mesas-alertas.css";

export const ETIQUETA_ESTADO = {
  RECIBIDO: "Recibido",
  EN_PREPARACION: "En preparación",
  LISTO: "Listo",
};

export const horaDeAlerta = formatearHora12;

const ESTADOS_ALERTA = [
  { estado: "RECIBIDO", etiqueta: "Recibidos", Icono: Clock },
  { estado: "EN_PREPARACION", etiqueta: "En preparación", Icono: ChefHat },
  { estado: "LISTO", etiqueta: "Listos", Icono: ConciergeBell },
];

/** /admin/sede/alertas — Alertas de pedido demorado del día (HU-25, HU-35). */
export default function AdminSedeAlertasPage() {
  const { alertasDemora } = useOutletContext();
  const { alertas, total, pagina, paginas, irAPagina, cargando, error, recargar } = alertasDemora;
  const [filtroEstado, setFiltroEstado] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const consulta = normalizarTexto(busqueda);
  const visibles = alertas.filter((alerta) =>
    (!filtroEstado || alerta.estado === filtroEstado) && normalizarTexto(alerta.codigo).includes(consulta)
  );
  const resumen = [
    { etiqueta: "Alertas de hoy", valor: total, Icono: BellRing, estado: "TOTAL" },
    ...ESTADOS_ALERTA.map((entrada) => ({ ...entrada, valor: alertas.filter((alerta) => alerta.estado === entrada.estado).length })),
  ];

  return (
    <div className="sede-operativa" data-pantalla="alertas-demora">
      <PanelTitulo titulo="Alertas de pedidos demorados" className="sede-operativa-titulo">
        Pedidos pagados que llevan más tiempo del configurado sin cambiar de estado. Se avisa una sola vez por pedido y estado.
      </PanelTitulo>

      {error && (
        <Alert variant="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{error}</span>
            <Button variant="outline" size="sm" onClick={() => recargar()}>Reintentar</Button>
          </div>
        </Alert>
      )}

      {(!cargando || alertas.length > 0) && !error && (
        <ul className="sede-operativa-resumen" aria-label="Resumen de alertas">
          {resumen.map(({ etiqueta, valor, Icono, estado }) => (
            <li key={estado} data-estado={estado}>
              <span className="sede-operativa-icono"><Icono aria-hidden="true" /></span>
              <div><span>{etiqueta}</span><strong>{valor}</strong>{estado !== "TOTAL" && <small>En esta página</small>}</div>
            </li>
          ))}
        </ul>
      )}

      <div className="sede-operativa-filtros sede-alertas-filtros">
        <Select aria-label="Filtrar alertas por estado" value={filtroEstado} onChange={(evento) => setFiltroEstado(evento.target.value)}>
          <option value="">Todos los estados</option>
          {ESTADOS_ALERTA.map(({ estado, etiqueta }) => <option key={estado} value={estado}>{etiqueta}</option>)}
        </Select>
        <label className="sede-productos-busqueda">
          <Search aria-hidden="true" /><span className="sr-only">Buscar por código en esta página</span>
          <input type="search" value={busqueda} onChange={(evento) => setBusqueda(evento.target.value)} placeholder="Buscar código en esta página…" />
        </label>
      </div>

      <section className="sede-operativa-panel" aria-labelledby="sede-alertas-lista-titulo">
        <div className="sede-operativa-cabecera">
          <h3 id="sede-alertas-lista-titulo"><BellRing aria-hidden="true" /> Alertas de hoy</h3>
        </div>
        {cargando && alertas.length === 0 ? (
          <LoadingPage message="Cargando alertas..." />
        ) : alertas.length === 0 && !error ? (
          <EmptyState
            icon={BellRing}
            title="Sin pedidos demorados hoy"
            description="Cuando un pedido pagado supere el tiempo de espera, aparecerá aquí al instante."
          />
        ) : visibles.length === 0 && !error ? (
          <p className="sede-operativa-vacio" role="status">No hay coincidencias en esta página.</p>
        ) : (
          <ul className="sede-alertas-lista" aria-label="Alertas de hoy">
            {visibles.map((alerta) => (
              <li key={`${alerta.pedido_id}:${alerta.estado}`} data-alerta-demora={alerta.codigo}>
                <span className="sede-operativa-icono"><ShoppingBag aria-hidden="true" /></span>
                <div className="sede-alerta-identidad">
                  <strong>Pedido {alerta.codigo}</strong>
                  {alerta.alertado_at && <p>Avisado a las {horaDeAlerta(alerta.alertado_at)}</p>}
                </div>
                <div><Badge variant={alerta.estado === "LISTO" ? "success" : "warning"}>{ETIQUETA_ESTADO[alerta.estado] || alerta.estado}</Badge></div>
                <div className="sede-alerta-demora">
                  <strong>Demorado · {alerta.demora_min != null ? `${alerta.demora_min} min` : `Más de ${alerta.umbral_min} min`}</strong>
                  <span>Umbral configurado: {alerta.umbral_min} min</span>
                </div>
                <Link className="sede-alerta-enlace" to={`/admin/sede/pedidos?pedido=${alerta.pedido_id}`}>
                  <Eye aria-hidden="true" /> Ver pedido
                </Link>
              </li>
            ))}
          </ul>
        )}
        {total > 0 && (
          <Paginador total={total} page={pagina} pages={paginas} onChange={irAPagina} cargando={cargando} etiqueta="alertas" />
        )}
      </section>
    </div>
  );
}
