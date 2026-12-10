import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@/utils/zodResolver";
import { Clock, LayoutGrid, ListFilter, MapPin, Search, ShoppingBag, UtensilsCrossed } from "lucide-react";
import { cartaService } from "@/services/cartaService";
import { takeawayService } from "@/services/takeawayService";
import { guardarTokenSeguimiento } from "@/services/seguimientoTokenStorage";
import { getErrorMessage } from "@/services/api";
import { takeawaySchema } from "@/schemas/takeawaySchema";
import { useCartStore } from "@/store/cartStore";
import { TarjetaPlatillo } from "@/components/carta/TarjetaPlatillo";
import { CarritoItem, ResumenCarrito } from "@/components/takeaway/CarritoTakeaway";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { Select } from "@/components/ui/Select";
import { FormField } from "@/components/ui/Label";
import { Alert, EmptyState, LoadingPage, Spinner } from "@/components/ui/Spinner";
import { sedeService } from "@/services/sedeService";
import { useSedeStore } from "@/store/sedeStore";
import { useAuthStore } from "@/store/authStore";
import { claveCheckout } from "@/utils/checkoutIdempotente";
import { imagenResponsiva } from "@/utils/imagenes";
import { normalizarTexto } from "@/utils/busqueda";
import "./carta-catalogo.css";
import "./takeaway-diseno.css";

// El endpoint heredado registra los pedidos Takeaway en la sede principal.
const SEDE_TAKEAWAY = 1;

export default function TakeawayPage() {
  const navigate = useNavigate();
  const sedeActiva = useSedeStore((state) => state.sede);
  const { items, agregarItem, actualizarCantidad, quitarItem, totalPrecio, totalItems, getItemsParaPedido, limpiarCarrito, sincronizarCatalogo } =
    useCartStore();
  const [categorias, setCategorias] = useState([]);
  const [sedePublica, setSedePublica] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [avisoCarrito, setAvisoCarrito] = useState(false);
  const [categoriaActiva, setCategoriaActiva] = useState(null);
  const [busqueda, setBusqueda] = useState("");
  const [orden, setOrden] = useState("destacados");
  const [verFiltros, setVerFiltros] = useState(false);
  const [soloDisponibles, setSoloDisponibles] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm({ resolver: zodResolver(takeawaySchema) });

  useEffect(() => {
    let vigente = true;
    sedeService.listar().then((sedes) => {
      if (vigente) setSedePublica(sedes.find((s) => s.id === SEDE_TAKEAWAY) ?? null);
    }).catch(() => {});
    cartaService
      .getCategorias(SEDE_TAKEAWAY)
      .then((categoriasSede) => {
        if (!vigente) return;
        setCategorias(categoriasSede);
        const depurados = sincronizarCatalogo(categoriasSede.flatMap((c) => c.platillos ?? []));
        setAvisoCarrito(depurados > 0);
      })
      .catch((err) => { if (vigente) setError(getErrorMessage(err)); })
      .finally(() => { if (vigente) setLoading(false); });
    return () => { vigente = false; };
  }, [sincronizarCatalogo]);

  const sede = sedePublica ?? (sedeActiva?.id === SEDE_TAKEAWAY ? sedeActiva : null);
  const nombreSede = sede?.nombre ?? "Sede 1";
  const url = sede?.portadas?.[0]?.url ?? sede?.portada_url;
  const foto = url ? imagenResponsiva(url, 1600) : null;
  const consulta = normalizarTexto(busqueda);
  const grupos = categorias.map((c) => ({
    ...c,
    platillos: (c.platillos ?? []).filter((p) => (
      (!soloDisponibles || p.disponible !== false) && normalizarTexto(p.nombre).includes(consulta)
    )),
  }));
  const grupoElegido = grupos.find((c) => c.id === categoriaActiva);
  const platillos = grupoElegido?.platillos ?? grupos.flatMap((c) => c.platillos);
  if (orden === "precio-asc") platillos.sort((a, b) => a.precio - b.precio);
  if (orden === "precio-desc") platillos.sort((a, b) => b.precio - a.precio);
  if (orden === "nombre") platillos.sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
  if (orden === "destacados") {
    const popular = (p) => Number(p.etiquetas?.includes("MAS_VENDIDO") ?? false);
    platillos.sort((a, b) => popular(b) - popular(a));
  }

  const onConfirmar = async (data) => {
    if (items.length === 0 || !categorias.length) {
      setError("Agrega al menos un platillo al carrito.");
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const datos = { ...data, items: getItemsParaPedido() };
      const intento = await claveCheckout({ takeaway: datos }, useAuthStore.getState().usuario?.id ?? null);
      const pedido = await takeawayService.crear(datos, intento.clave);
      const codigo = pedido.codigo || pedido.codigo_seguimiento;
      if (pedido.token_seguimiento) guardarTokenSeguimiento(codigo, pedido.token_seguimiento);
      limpiarCarrito();
      intento.limpiar();
      navigate(`/takeaway/estado/${encodeURIComponent(codigo)}`, { replace: true });
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingPage message="Cargando menú..." />;

  return (
    <div className="takeaway-pagina">
      <header className="takeaway-portada">
        {foto && <img src={foto.src} srcSet={foto.srcSet} alt="" fetchpriority="high" onError={(e) => { e.currentTarget.hidden = true; }} />}
        <div className="takeaway-ancho takeaway-presentacion">
          <h1><ShoppingBag aria-hidden="true" /> <span>Pedido <strong>Takeaway</strong></span></h1>
          <p>Selecciona tus platillos favoritos y recógelos en el restaurante.</p>
          <p className="takeaway-presentacion-recojo"><Clock aria-hidden="true" /> Recojo en {nombreSede}</p>
        </div>
      </header>
      <div className="takeaway-ancho takeaway-layout">
        <div className="takeaway-herramientas">
          <div className="catalogo-barra">
            <div className="catalogo-busqueda relative">
              <label className="sr-only" htmlFor="takeaway-buscar">Buscar plato por nombre</label>
              <Search className="pointer-events-none absolute top-1/2 -translate-y-1/2 text-brand-accent" aria-hidden="true" />
              <Input id="takeaway-buscar" type="search" placeholder="Buscar plato por nombre" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
            </div>
            <Button variant="outline" className="catalogo-toggle" type="button" aria-expanded={verFiltros} aria-controls="takeaway-filtros" onClick={() => setVerFiltros(!verFiltros)}>
              <ListFilter aria-hidden="true" /> Filtros
            </Button>
            <label className="catalogo-orden">
              <span>Ordenar por</span>
              <Select value={orden} onChange={(e) => setOrden(e.target.value)}>
                <option value="destacados">Destacados</option>
                <option value="precio-asc">Menor precio</option>
                <option value="precio-desc">Mayor precio</option>
                <option value="nombre">Nombre</option>
              </Select>
            </label>
          </div>
          <div id="takeaway-filtros" className="takeaway-filtros" hidden={!verFiltros}>
            <label><input type="checkbox" checked={soloDisponibles} onChange={(e) => setSoloDisponibles(e.target.checked)} /> Solo platillos disponibles</label>
          </div>
          {items.length > 0 && <a className="takeaway-ver-pedido" href="#pedido-takeaway">Ver pedido ({totalItems()})</a>}
        </div>

        <nav className="takeaway-categorias" aria-label="Categorías de Takeaway">
          <button type="button" aria-pressed={categoriaActiva === null} onClick={() => setCategoriaActiva(null)}>
            <LayoutGrid aria-hidden="true" /> <span>Todas las categorías</span>
          </button>
          {grupos.map((c) => (
            <button key={c.id} type="button" aria-pressed={categoriaActiva === c.id} onClick={() => setCategoriaActiva(c.id)}>
              <UtensilsCrossed aria-hidden="true" /> <span>{c.nombre}</span> <span aria-hidden="true">({c.platillos.length})</span>
            </button>
          ))}
        </nav>

        <section className="takeaway-menu" aria-label="Platillos para recoger">
          <h2>{grupoElegido?.nombre ?? "Platillos para recoger"}</h2>
          <p className="sr-only" role="status">{platillos.length === 1 ? "1 plato encontrado" : `${platillos.length} platos encontrados`}</p>
          {platillos.length ? (
            <div className="takeaway-platillos">
              {platillos.map((p) => <TarjetaPlatillo key={p.id} platillo={p} catalogo showAdd onAgregar={agregarItem} />)}
            </div>
          ) : (
            <EmptyState icon={UtensilsCrossed} title="No hay platillos disponibles" description={
              consulta || soloDisponibles
                ? "Prueba otra búsqueda o desactiva los filtros."
                : categoriaActiva
                  ? "Esta categoría todavía no tiene platillos publicados."
                  : "La carta está siendo actualizada. Vuelve a intentarlo en unos minutos."
            } />
          )}
        </section>

        <aside className="takeaway-pedido" id="pedido-takeaway" aria-label="Pedido Takeaway" tabIndex={-1}>
          {error && <Alert variant="error">{error}</Alert>}
          {avisoCarrito && <Alert variant="info">Retiramos del carrito los platos que ya no están disponibles para recojo en {nombreSede}.</Alert>}
          <ResumenCarrito
            items={items}
            total={totalPrecio()}
            cantidad={totalItems()}
            renderItem={(item) => (
              <CarritoItem
                key={item.platillo_id}
                item={item}
                onUpdate={actualizarCantidad}
                onRemove={quitarItem}
              />
            )}
          >
            {items.length > 0 && categorias.length > 0 && (
                <form onSubmit={handleSubmit(onConfirmar)} className="takeaway-datos">
                  <FormField label="Tu nombre" required error={errors.cliente_nombre?.message}>
                    <Input {...register("cliente_nombre")} placeholder="Nombre completo" />
                  </FormField>
                  <FormField label="Teléfono" required error={errors.cliente_contacto?.message}>
                    <InputCelular {...register("cliente_contacto")} error={errors.cliente_contacto} />
                  </FormField>
                  <Button type="submit" variant="orange" className="w-full" disabled={submitting}>
                    {submitting ? <Spinner size="sm" /> : "Confirmar pedido"}
                  </Button>
                </form>
            )}
            <div className="takeaway-recojo">
              <MapPin aria-hidden="true" />
              <div><strong>Recoger en: {nombreSede}</strong>{sede?.direccion && <p>{sede.direccion}</p>}</div>
            </div>
          </ResumenCarrito>
        </aside>
      </div>
    </div>
  );
}
