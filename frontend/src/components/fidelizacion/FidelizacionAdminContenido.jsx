import { CalendarDays, CircleCheck, CircleX, Crown, Database, Layers, LayoutGrid, Pencil, Plus, Power, Star, Ticket } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/Spinner";
import { formatearPrecio } from "@/utils/formatters";

export const NIVELES_ETIQUETA = { BRONCE: "Bronce", PLATA: "Plata", ORO: "Oro" };

const numeros = new Intl.NumberFormat("es-PE");
const multiplicadores = new Intl.NumberFormat("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
const FILTROS = [
  { clave: "todos", etiqueta: "Todos", icono: LayoutGrid },
  { clave: "activos", etiqueta: "Activos", icono: CircleCheck },
  { clave: "inactivos", etiqueta: "Inactivos", icono: CircleX },
];

export function ResumenFidelizacion({ niveles, totalCupones }) {
  const metricas = [
    ["Niveles de fidelización", Object.keys(NIVELES_ETIQUETA).length, Crown, "terracota"],
    ["Cupones creados", numeros.format(totalCupones), Ticket, "violeta"],
    ["Puntos para nivel Oro", numeros.format(niveles.nivel_oro_min), Star, "ambar"],
    ["Multiplicador Oro", `${multiplicadores.format(niveles.multiplicador_oro)}×`, Database, "azul"],
  ];
  return (
    <section className="fidelizacion-resumen" aria-label="Resumen de fidelización">
      {metricas.map(([etiqueta, valor, Icono, tono]) => (
        <div key={etiqueta} className="fidelizacion-metrica" data-tono={tono}>
          <span className="fidelizacion-emblema" aria-hidden="true"><Icono /></span>
          <p>{etiqueta}<strong>{valor}</strong></p>
        </div>
      ))}
    </section>
  );
}

function TarjetaCupon({ item, enVuelo, onEditar, onAlternar }) {
  const porcentaje = item.tipo_descuento === "PORCENTAJE";
  const descuento = porcentaje ? `${item.valor}%` : formatearPrecio(item.valor);
  const EstadoIcono = item.activo ? CircleCheck : CircleX;

  return (
    <li className="fidelizacion-cupon" data-catalogo-admin={item.nombre}>
      <article className="fidelizacion-cupon-interior">
        <span className="fidelizacion-ticket" aria-hidden="true" data-tono={porcentaje ? "violeta" : "ambar"}>
          <strong>{porcentaje ? "%" : "S/"}</strong>
        </span>
        <div className="fidelizacion-cupon-info">
          <h4>{item.nombre}</h4>
          <ul className="fidelizacion-cupon-datos">
            <li><Ticket aria-hidden="true" /> {descuento} de descuento · {numeros.format(item.puntos_requeridos)} puntos</li>
            <li><Layers aria-hidden="true" /> Nivel mínimo {NIVELES_ETIQUETA[item.nivel_minimo]}</li>
            <li><CalendarDays aria-hidden="true" /> Vigencia: {item.vigencia_dias} {Number(item.vigencia_dias) === 1 ? "día" : "días"}
              {Number(item.monto_minimo_pedido) > 0 && ` · Pedido mínimo: ${formatearPrecio(item.monto_minimo_pedido)}`}
            </li>
          </ul>
        </div>
        <div className="fidelizacion-cupon-controles">
          <span className="fidelizacion-estado" data-activo={item.activo}><EstadoIcono aria-hidden="true" /> {item.activo ? "Activo" : "Inactivo"}</span>
          <div className="fidelizacion-cupon-acciones">
            <Button type="button" size="sm" variant="outline" className="fidelizacion-secundario" disabled={enVuelo} onClick={() => onEditar(item)}>
              <Pencil className="h-4 w-4" aria-hidden="true" /> Editar
            </Button>
            <Button
              type="button" size="sm" variant="outline" className={item.activo ? "fidelizacion-desactivar" : "fidelizacion-activar"}
              disabled={enVuelo} onClick={(evento) => onAlternar(item, evento.currentTarget)}
            >
              <Power className="h-4 w-4" aria-hidden="true" />
              {enVuelo ? (item.activo ? "Desactivando…" : "Activando…") : item.activo ? "Desactivar" : "Activar"}
            </Button>
          </div>
        </div>
      </article>
    </li>
  );
}

export function CatalogoFidelizacion({ catalogo, filtro, onFiltrar, filtrosRef, idsEnVuelo, onNuevo, onEditar, onAlternar, aviso }) {
  const activos = catalogo.filter((item) => item.activo).length;
  const conteo = { todos: catalogo.length, activos, inactivos: catalogo.length - activos };
  const visibles = catalogo.filter((item) => filtro === "todos" || Boolean(item.activo) === (filtro === "activos"));

  return (
    <section className="fidelizacion-panel" aria-labelledby="catalogo-title">
      <header className="fidelizacion-panel-cabecera">
        <div className="fidelizacion-panel-titulo">
          <span className="fidelizacion-emblema" aria-hidden="true"><Ticket /></span>
          <div>
            <h3 id="catalogo-title">Catálogo de cupones</h3>
            <p>Administra los cupones disponibles para canjear con puntos.</p>
          </div>
        </div>
        <Button type="button" variant="orange" className="fidelizacion-primario" onClick={onNuevo}>
          <Plus className="h-5 w-5" aria-hidden="true" /> Nuevo cupón
        </Button>
      </header>
      {aviso}
      <div className="fidelizacion-filtros" role="group" aria-label="Estado de los cupones" ref={filtrosRef}>
        {FILTROS.map(({ clave, etiqueta, icono: Icono }) => (
          <button type="button" key={clave} data-filtro={clave} aria-pressed={filtro === clave}
            aria-label={`Ver ${etiqueta.toLowerCase()} (${conteo[clave]})`} onClick={() => onFiltrar(clave)}>
            <Icono aria-hidden="true" /> {etiqueta} ({conteo[clave]})
          </button>
        ))}
      </div>

      {visibles.length ? (
        <ul className="fidelizacion-cupones" aria-label="Cupones del catálogo">
          {visibles.map((item) => <TarjetaCupon key={item.id} item={item} enVuelo={idsEnVuelo.has(item.id)} onEditar={onEditar} onAlternar={onAlternar} />)}
        </ul>
      ) : (
        <EmptyState icon={Ticket} title={catalogo.length === 0 ? "El catálogo está vacío" : `No hay cupones ${filtro}`} description={
          catalogo.length === 0 ? "Crea el primer cupón para que los clientes puedan canjear sus puntos." : "Selecciona otro filtro para consultar el catálogo."
        } />
      )}
    </section>
  );
}
