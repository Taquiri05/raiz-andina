import { useState, useEffect, useCallback, useRef } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { ConciergeBell, UtensilsCrossed } from "lucide-react";
import { cartaService } from "@/services/cartaService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { CartaHero, armarDestacados, recomendadoSinFoto } from "@/components/carta/CartaHero";
import { RecomendadoDelDia } from "@/components/carta/RecomendadoDelDia";
import { TarjetaPlatillo } from "@/components/carta/TarjetaPlatillo";
import { useOpinionesCarta } from "@/hooks/useOpinionesCarta";
import { BarraFiltrosCarta } from "@/components/carta/BarraFiltrosCarta";
import { FILTROS_VACIOS, contarPlatillos, filtrarCarta, hayFiltrosActivos } from "@/utils/busqueda";
import { LoadingPage, Alert } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";
import "./carta-catalogo.css";

function EncabezadoCarta() {
  return (
    <header className="catalogo-encabezado">
      <svg className="catalogo-montanas" viewBox="0 0 400 110" fill="none" aria-hidden="true">
        <path id="catalogo-relieve" d="m4 97 68-38 21 12 59-51 31 25 49-37 94 67 19-9 51 32M72 59l-8 22 21-11m67-50-19 39 15-8-5 19 29-30m60-32-20 45 25-16 15 20 4-9 24 21m-97-24-15 26 23-16 17 18" stroke="currentColor" strokeWidth="1.5" />
      </svg>
      <svg className="catalogo-montanas catalogo-montanas-derecha" viewBox="0 0 400 110" fill="none" aria-hidden="true">
        <use href="#catalogo-relieve" />
      </svg>
      <span className="catalogo-sello" aria-hidden="true"><ConciergeBell /></span>
      <h2 id="catalogo-titulo">Nuestra Carta</h2>
      <p>Descubre los auténticos sabores de Ayacucho</p>
    </header>
  );
}

function CartaVacia({ resultadosRef }) {
  return (
    <div ref={resultadosRef} className="resultados-carta flex flex-col items-center justify-center text-center py-20">
      <UtensilsCrossed className="h-12 w-12 text-brand-orange/50 mb-4" strokeWidth={1.5} />
      <h2 className="font-display text-xl font-bold text-brand-brick mb-2">
        Todavía no hay platillos publicados
      </h2>
      <p className="text-brand-muted max-w-md">
        Esta sede está preparando su carta. Vuelve a intentarlo en un momento, o elige otra
        sede desde el navbar.
      </p>
    </div>
  );
}

/**
 * RF-MEN-00/01/02: carta pública de la sede elegida en /elegir-sede (Paso 8).
 * Sin sede en el store, redirige ahí antes de mostrar nada.
 */
export default function CartaDigitalPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { sedeId, sede, elegirSede } = useSedeStore();
  const agregarItem = useCarritoStore((s) => s.agregarItem);
  const [categorias, setCategorias] = useState([]);
  const [recomendado, setRecomendado] = useState(null);
  const [filtros, setFiltros] = useState(FILTROS_VACIOS);
  const [orden, setOrden] = useState("destacados");
  const resultadosRef = useRef(null);
  const [solicitudDesplazamiento, setSolicitudDesplazamiento] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [avisoCarritoVaciado, setAvisoCarritoVaciado] = useState(
    Boolean(location.state?.carritoVaciado)
  );

  useEffect(() => {
    if (!sedeId) {
      const destino = location.hash === "#carta" ? "/elegir-sede?regreso=carta" : "/elegir-sede";
      navigate(destino, { replace: true });
    }
  }, [sedeId, navigate, location.hash]);

  useEffect(() => {
    if (!sedeId || loading) return;
    const behavior = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    if (location.hash === "#carta") {
      const catalogo = document.getElementById("carta");
      catalogo?.focus({ preventScroll: true });
      catalogo?.scrollIntoView({ behavior });
    } else if (!location.hash) {
      document.getElementById("portada")?.focus({ preventScroll: true });
      window.scrollTo({ top: 0, behavior });
    }
  }, [sedeId, loading, location.hash, location.key]);

  const seleccionarCategoria = (categoriaId) => {
    setFiltros((actuales) => ({ ...actuales, categoriaId }));
    setSolicitudDesplazamiento((actual) => actual + 1);
  };

  useEffect(() => {
    if (!solicitudDesplazamiento || loading || error || !resultadosRef.current) return;
    const reducido = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    resultadosRef.current.scrollIntoView({ behavior: reducido ? "instant" : "smooth", block: "start" });
    setSolicitudDesplazamiento(0);
  }, [solicitudDesplazamiento, loading, error]);

  // La sede guardada en el navegador puede ser anterior a un cambio de portada: se refresca en silencio.
  useEffect(() => {
    if (!sedeId) return;
    sedeService
      .listar()
      .then((sedes) => {
        const actual = sedes.find((s) => s.id === sedeId);
        if (actual) elegirSede(actual);
      })
      .catch(() => {});
  }, [sedeId, elegirSede]);

  useEffect(() => {
    if (!sedeId) return;
    setLoading(true);
    setError("");
    cartaService
      .getCategorias(sedeId)
      .then(setCategorias)
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
    // El recomendado de hoy va aparte (sin caché); si falla, la carta se muestra igual.
    cartaService
      .getRecomendadoDelDia(sedeId)
      .then((r) => setRecomendado(r.platillo))
      .catch(() => setRecomendado(null));
  }, [sedeId]);

  // Al calificar, el promedio de ese plato se actualiza en pantalla sin recargar la carta (el servidor ya invalidó la caché).
  const alCalificar = useCallback((productoId, { promedio, total }) => {
    const aplicar = (p) =>
      p.id === productoId ? { ...p, calificacion_promedio: promedio, calificacion_total: total } : p;
    setCategorias((cats) => cats.map((c) => ({ ...c, platillos: c.platillos?.map(aplicar) })));
    setRecomendado((r) => (r ? aplicar(r) : r));
  }, []);
  const opiniones = useOpinionesCarta(sedeId, alCalificar);

  const agregar = (platillo) => {
    setAvisoCarritoVaciado(false);
    agregarItem(platillo, sedeId);
  };

  if (!sedeId) return null;
  if (loading) return <LoadingPage message="Cargando la carta..." />;

  // HU-12: se filtra en el navegador sobre la carta ya cargada (sin volver a llamar al servidor).
  const filtrando = hayFiltrosActivos(filtros);
  const categoriasConProductos = filtrarCarta(categorias, filtros, opiniones.favoritos);
  const totalResultados = contarPlatillos(categoriasConProductos);
  const destacados = armarDestacados(recomendado, categorias);
  const hayCarta = categorias.some((c) => c.platillos?.length > 0);
  const categoriaElegida = categorias.find((c) => String(c.id) === filtros.categoriaId);
  const categoriaVacia = categoriaElegida && !categoriaElegida.platillos?.length;
  const platillos = categoriasConProductos.flatMap((categoria) => categoria.platillos);
  if (orden === "precio-asc") platillos.sort((a, b) => a.precio - b.precio);
  if (orden === "precio-desc") platillos.sort((a, b) => b.precio - a.precio);
  if (orden === "nombre") platillos.sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
  if (orden === "destacados") {
    const prioridad = (plato) => plato.id === recomendado?.id ? 0 : plato.etiquetas?.includes("MAS_VENDIDO") ? 1 : 2;
    platillos.sort((a, b) => prioridad(a) - prioridad(b));
  }

  return (
    <>
      <CartaHero sede={sede} destacados={destacados} onAgregar={agregar} />
      <section id="carta" tabIndex={-1} className="catalogo-carta" aria-labelledby="catalogo-titulo">
        <EncabezadoCarta />
        <div className="catalogo-contenido">
          {avisoCarritoVaciado && (
            <Alert variant="info" className="mb-6">
              Vaciamos tu carrito anterior porque cambiaste de sede: no se pueden mezclar
              productos de sedes distintas en un mismo pedido.
            </Alert>
          )}
          {error && (
            <Alert variant="error" className="mb-6">
              {error}
            </Alert>
          )}

          {opiniones.aviso && (
            <Alert variant="error" className="mb-6">
              {opiniones.aviso}
            </Alert>
          )}
          {!error && categorias.length > 0 && (
            <BarraFiltrosCarta
              filtros={filtros}
              onCambiar={setFiltros}
              onSeleccionarCategoria={seleccionarCategoria}
              onLimpiar={() => setFiltros(FILTROS_VACIOS)}
              categorias={categorias}
              totalResultados={totalResultados}
              esCliente={opiniones.esCliente}
              totalFavoritos={opiniones.favoritos.size}
              orden={orden}
              onOrdenar={setOrden}
            />
          )}
          {!error && !filtrando && recomendadoSinFoto(recomendado) && (
            <RecomendadoDelDia platillo={recomendado} onAgregar={agregar} opiniones={opiniones} />
          )}

          {!error && (categoriaVacia || (hayCarta && platillos.length === 0)) ? (
            <div ref={resultadosRef} className="resultados-carta text-center text-brand-muted py-12" data-sin-resultados>
              <p className="mb-4">
                {categoriaVacia
                  ? `Todavía no hay platos publicados en «${categoriaElegida.nombre}».`
                  : filtros.soloFavoritos && !opiniones.favoritos.size
                    ? "Todavía no tienes favoritos en esta sede. Toca el corazón de un plato para guardarlo."
                    : "No encontramos platos con esos filtros."}
              </p>
              <Button type="button" variant="outline" onClick={() => setFiltros(FILTROS_VACIOS)} data-limpiar-vacio>
                Limpiar filtros
              </Button>
            </div>
          ) : !error && categoriasConProductos.length === 0 ? (
            <CartaVacia resultadosRef={resultadosRef} />
          ) : (
            <div ref={resultadosRef} className="catalogo-grilla resultados-carta">
              {platillos.map((platillo, index) => (
                <TarjetaPlatillo
                  key={platillo.id}
                  platillo={platillo}
                  index={index}
                  showAdd
                  onAgregar={agregar}
                  opiniones={opiniones}
                  catalogo
                  recomendado={platillo.id === recomendado?.id}
                />
              ))}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
