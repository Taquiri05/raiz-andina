import { useState, useEffect, useCallback } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import { UtensilsCrossed } from "lucide-react";
import { cartaService } from "@/services/cartaService";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { CartaHero, armarDestacados, recomendadoSinFoto } from "@/components/carta/CartaHero";
import { RecomendadoDelDia } from "@/components/carta/RecomendadoDelDia";
import { SeccionCategoria } from "@/components/carta/SeccionCategoria";
import { useOpinionesCarta } from "@/hooks/useOpinionesCarta";
import { BarraFiltrosCarta } from "@/components/carta/BarraFiltrosCarta";
import { FILTROS_VACIOS, contarPlatillos, filtrarCarta, hayFiltrosActivos } from "@/utils/busqueda";
import { LoadingPage, Alert } from "@/components/ui/Spinner";
import { Button } from "@/components/ui/Button";

function CartaVacia() {
  return (
    <div className="flex flex-col items-center justify-center text-center py-20">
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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [avisoCarritoVaciado, setAvisoCarritoVaciado] = useState(
    Boolean(location.state?.carritoVaciado)
  );

  useEffect(() => {
    if (!sedeId) {
      navigate("/elegir-sede", { replace: true });
    }
  }, [sedeId, navigate]);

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

  return (
    <>
      <CartaHero sede={sede} destacados={destacados} onAgregar={agregar} />
      <div className="page-container">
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
        {!error && !filtrando && recomendadoSinFoto(recomendado) && (
          <RecomendadoDelDia platillo={recomendado} onAgregar={agregar} opiniones={opiniones} />
        )}
        {!error && hayCarta && (
          <BarraFiltrosCarta
            filtros={filtros}
            onCambiar={setFiltros}
            onLimpiar={() => setFiltros(FILTROS_VACIOS)}
            categorias={categorias.filter((c) => c.platillos?.length > 0)}
            totalResultados={totalResultados}
            esCliente={opiniones.esCliente}
            totalFavoritos={opiniones.favoritos.size}
          />
        )}

        {!error && hayCarta && categoriasConProductos.length === 0 ? (
          <div className="text-center text-brand-muted py-12" data-sin-resultados>
            <p className="mb-4">
              {filtros.soloFavoritos && !opiniones.favoritos.size
                ? "Todavía no tienes favoritos en esta sede. Toca el corazón de un plato para guardarlo."
                : "No encontramos platos con esos filtros."}
            </p>
            <Button type="button" variant="outline" onClick={() => setFiltros(FILTROS_VACIOS)} data-limpiar-vacio>
              Limpiar filtros
            </Button>
          </div>
        ) : !error && categoriasConProductos.length === 0 ? (
          <CartaVacia />
        ) : (
          categoriasConProductos.map((categoria) => (
            <SeccionCategoria
              key={categoria.id}
              categoria={categoria}
              onAgregar={agregar}
              opiniones={opiniones}
            />
          ))
        )}
      </div>
    </>
  );
}
