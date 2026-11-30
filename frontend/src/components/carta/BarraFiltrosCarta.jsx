import { CakeSlice, ConciergeBell, CookingPot, CupSoda, ListFilter, Salad, Search, Soup, X } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { ETIQUETAS_PRODUCTO, ORDEN_ETIQUETAS } from "./etiquetas";
import { useState } from "react";
import { hayValoresEnFiltros, normalizarTexto } from "@/utils/busqueda";

/**
 * Buscador y filtros de la carta (HU-12). Filtra en el navegador sobre la carta ya cargada: no recarga ni llama al
 * servidor. Cada control tiene su etiqueta; la cantidad de resultados se anuncia con aria-live; usable a 360 px.
 */
const CAMPO =
  "min-h-14 rounded-xl border-2 border-brand-accent bg-brand-surface px-4 text-base font-semibold text-brand-ink shadow-card transition duration-150 " +
  "placeholder:font-medium placeholder:text-brand-ink/75 hover:border-brand-brick hover:shadow-elevated " +
  "focus:border-brand-brick focus:ring-4 focus:ring-brand-gold focus:ring-offset-0";
const ETIQUETA_CAMPO = "mb-1.5 block text-base font-semibold text-brand-ink";

function iconoCategoria(nombre) {
  const texto = normalizarTexto(nombre);
  if (/caldo|sopa/.test(texto)) return Soup;
  if (/entrada|ensalada/.test(texto)) return Salad;
  if (/bebida|refresco/.test(texto)) return CupSoda;
  if (/postre/.test(texto)) return CakeSlice;
  return CookingPot;
}

export function BarraFiltrosCarta({ filtros, onCambiar, onSeleccionarCategoria, onLimpiar, categorias, totalResultados, esCliente, totalFavoritos, orden, onOrdenar }) {
  const cambiar = (campo) => (e) => onCambiar({ ...filtros, [campo]: e.target.value });
  const activos = hayValoresEnFiltros(filtros);
  // Al limpiar se vuelven a montar los campos: un número a medio escribir («1e») no vive en el estado y, si no, quedaría a la vista.
  const [reinicio, setReinicio] = useState(0);
  const [avanzados, setAvanzados] = useState(() => !window.matchMedia?.("(max-width: 767px)")?.matches);
  const limpiar = () => {
    onLimpiar();
    setReinicio((n) => n + 1);
  };

  return (
    <section aria-label="Buscar y filtrar la carta" className="catalogo-filtros" data-filtros-carta>
      <div className="catalogo-barra">
        <div className="catalogo-busqueda relative" key={`texto-${reinicio}`}>
          <label htmlFor="buscar-plato" className="sr-only">
            Buscar plato por nombre
          </label>
          <Search className="pointer-events-none absolute left-4 top-1/2 h-6 w-6 -translate-y-1/2 text-brand-accent" aria-hidden="true" />
          <Input
            id="buscar-plato"
            type="search"
            value={filtros.texto}
            onChange={cambiar("texto")}
            placeholder="Buscar plato por nombre"
            className={`${CAMPO} pl-12`}
            autoComplete="off"
          />
        </div>
        <Button type="button" variant="outline" className="catalogo-toggle" aria-expanded={avanzados} aria-controls="catalogo-avanzados" onClick={() => setAvanzados(!avanzados)}>
          <ListFilter aria-hidden="true" /> Filtros
        </Button>
        <label className="catalogo-orden">
          <span>Ordenar por</span>
          <Select value={orden} onChange={(e) => onOrdenar(e.target.value)}>
            <option value="destacados">Destacados</option>
            <option value="precio-asc">Menor precio</option>
            <option value="precio-desc">Mayor precio</option>
            <option value="nombre">Nombre</option>
          </Select>
        </label>
      </div>

      <div className="catalogo-categorias" aria-label="Categorías de la carta" role="group">
        <button type="button" aria-pressed={!filtros.categoriaId} onClick={() => onSeleccionarCategoria("")}>
          <ConciergeBell aria-hidden="true" /> Todos
        </button>
        {categorias.map((categoria) => {
          const Icono = iconoCategoria(categoria.nombre);
          const id = String(categoria.id);
          return (
            <h3 key={id}>
              <button type="button" aria-pressed={filtros.categoriaId === id} onClick={() => onSeleccionarCategoria(id)}>
                <Icono aria-hidden="true" /> <span>{categoria.nombre}</span>
              </button>
            </h3>
          );
        })}
      </div>

      <div id="catalogo-avanzados" className="catalogo-avanzados" hidden={!avanzados} key={`campos-${reinicio}`}>
        <div>
          <label htmlFor="filtro-categoria" className={ETIQUETA_CAMPO}>
            Categoría
          </label>
          <Select id="filtro-categoria" className={CAMPO} value={filtros.categoriaId} onChange={(e) => onSeleccionarCategoria(e.target.value)}>
            <option value="">Todas</option>
            {categorias.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <label htmlFor="filtro-etiqueta" className={ETIQUETA_CAMPO}>
            Etiqueta
          </label>
          <Select id="filtro-etiqueta" className={CAMPO} value={filtros.etiqueta} onChange={cambiar("etiqueta")}>
            <option value="">Todas</option>
            {ORDEN_ETIQUETAS.map((e) => (
              <option key={e} value={e}>
                {ETIQUETAS_PRODUCTO[e].label}
              </option>
            ))}
          </Select>
        </div>
        <div>
          <label htmlFor="filtro-precio-min" className={ETIQUETA_CAMPO}>
            Precio mínimo (S/)
          </label>
          <Input id="filtro-precio-min" className={CAMPO} type="number" inputMode="decimal" min="0" step="0.5" value={filtros.precioMin} onChange={cambiar("precioMin")} />
        </div>
        <div>
          <label htmlFor="filtro-precio-max" className={ETIQUETA_CAMPO}>
            Precio máximo (S/)
          </label>
          <Input id="filtro-precio-max" className={CAMPO} type="number" inputMode="decimal" min="0" step="0.5" value={filtros.precioMax} onChange={cambiar("precioMax")} />
        </div>
      </div>

      <div className="catalogo-resultados">
        {esCliente && (
          <Button
            type="button"
            variant={filtros.soloFavoritos ? "orange" : "outline"}
            size="sm"
            aria-pressed={filtros.soloFavoritos}
            onClick={() => onCambiar({ ...filtros, soloFavoritos: !filtros.soloFavoritos })}
            data-filtro-favoritos
          >
            Mis favoritos ({totalFavoritos})
          </Button>
        )}
        <Button type="button" variant="outline" size="md" className="border-2 border-brand-accent text-base text-brand-accent hover:bg-brand-accent hover:text-brand-surface" onClick={limpiar} disabled={!activos} data-limpiar-filtros>
          <X className="h-4 w-4" aria-hidden="true" />
          Limpiar filtros
        </Button>
        <p className="text-lg font-bold text-brand-brick" role="status" aria-live="polite" data-resultados>
          {totalResultados === 1 ? "1 plato encontrado" : `${totalResultados} platos encontrados`}
        </p>
      </div>
    </section>
  );
}
