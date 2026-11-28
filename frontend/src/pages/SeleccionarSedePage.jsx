import { formatearHorario12 } from "@/utils/fechaHora";
import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Award, Check, Clock, LogIn, MapPin, Phone } from "lucide-react";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useCarritoStore } from "@/store/carritoStore";
import { Button } from "@/components/ui/Button";
import { formatearTelefono } from "@/utils/peru";
import { LoadingPage, Alert } from "@/components/ui/Spinner";
import { ImagenProducto } from "@/components/ui/ImagenProducto";
import { PlatilloSinFoto } from "@/components/carta/PlatilloSinFoto";
import "./seleccionar-sede.css";

function TarjetaSede({ sede, activa, horario, onElegir }) {
  const portada = sede.portadas?.[0]?.url ?? sede.portada_url;
  const idNombre = `sede-nombre-${sede.id}`;
  const idAccion = `sede-accion-${sede.id}`;

  return (
    <article className="sedes-tarjeta" data-seleccionada={activa} onClick={() => onElegir(sede)}>
      <ImagenProducto
        url={portada}
        alt={`Portada de ${sede.nombre}`}
        ancho={800}
        proporcion="2/1"
        forzarCover
        className="sedes-foto"
        fallback={<PlatilloSinFoto />}
      />
      <div className="sedes-tarjeta-cuerpo">
        <h3 id={idNombre}>{sede.nombre}</h3>
        <div className="sedes-datos">
          {sede.direccion && <p><MapPin aria-hidden="true" /> {sede.direccion}</p>}
          {horario && <p><Clock aria-hidden="true" /> {horario}</p>}
          {sede.telefono && <p><Phone aria-hidden="true" /> {formatearTelefono(sede.telefono)}</p>}
        </div>
        <button type="button" className="sedes-accion" aria-labelledby={`${idNombre} ${idAccion}`}>
          {activa ? <Check aria-hidden="true" /> : <LogIn aria-hidden="true" />}
          <span id={idAccion}>{activa ? "Sede seleccionada" : "Elegir esta sede"}</span>
        </button>
      </div>
    </article>
  );
}

/**
 * RF-MEN-00: el cliente elige su sede antes de ver la carta o pedir. Se
 * guarda en useSedeStore (persistido) para no volver a preguntar en cada
 * visita. Esta pantalla es la única pieza de este paso que toca el flujo
 * de "antes de la carta" — la carta en sí es del Paso 9.
 */
export default function SeleccionarSedePage() {
  const navigate = useNavigate();
  const { sedeId, elegirSede } = useSedeStore();
  const [searchParams] = useSearchParams();
  const [sedes, setSedes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    let vigente = true;
    sedeService
      .listar()
      .then((datos) => { if (vigente) setSedes(datos); })
      .catch((err) => { if (vigente) setError(getErrorMessage(err)); })
      .finally(() => { if (vigente) setLoading(false); });
    return () => { vigente = false; };
  }, [intento]);

  const reintentar = () => {
    setError("");
    setLoading(true);
    setIntento((actual) => actual + 1);
  };

  const onElegir = (sede) => {
    const carritoVaciado = useCarritoStore.getState().sincronizarSede(sede.id);
    elegirSede(sede);
    const origen = searchParams.get("regreso");
    const regreso = origen === "/reservas" ? "/reservas" : origen === "carta" ? "/#carta" : "/";
    navigate(regreso, carritoVaciado ? { state: { carritoVaciado: true } } : undefined);
  };

  const horarios = sedes.map((sede) => formatearHorario12(sede.hora_apertura, sede.hora_cierre));
  const horarioComun = sedes.length > 1 && horarios.every((horario) => horario && horario === horarios[0])
    ? horarios[0] : null;

  return (
    <div className="sedes-publicas">
      <header className="sedes-portada">
        <div className="sedes-ancho">
          <p className="sedes-etiqueta">Nuestras sedes</p>
          <h1 aria-label="Conoce nuestras sedes. Elige tu sede">Conoce nuestras <span>Sedes</span></h1>
          <p className="sedes-descripcion">
            Visítanos en la sede de tu preferencia y disfruta de la auténtica cocina ayacuchana.
          </p>
        </div>
      </header>

      <div className="sedes-ancho sedes-contenido">
        {loading ? <LoadingPage message="Buscando sedes…" /> : error ? (
          <div className="sedes-estado">
            <Alert variant="error">{error}</Alert>
            <Button type="button" onClick={reintentar}>Reintentar</Button>
          </div>
        ) : sedes.length === 0 ? (
          <p className="sedes-estado sedes-vacio" role="status">No hay sedes activas en este momento.</p>
        ) : (
          <>
            <div className="sedes-grilla">
              {sedes.map((sede, indice) => (
                <TarjetaSede key={sede.id} sede={sede} activa={sede.id === sedeId} horario={horarios[indice]} onElegir={onElegir} />
              ))}
            </div>
            <ul className="sedes-beneficios" aria-label="Beneficios de nuestras sedes">
              <li><MapPin aria-hidden="true" /><div><strong>Ubicaciones estratégicas</strong><p>Encuentra la sede más cercana en Ayacucho.</p></div></li>
              <li><Clock aria-hidden="true" /><div><strong>{horarioComun ? "Mismo horario en todas las sedes" : "Horarios por sede"}</strong><p>{horarioComun ?? "Consulta el horario de la sede que elijas."}</p></div></li>
              <li><Award aria-hidden="true" /><div><strong>La misma calidad y sabor</strong><p>En cualquiera de nuestras sedes.</p></div></li>
            </ul>
          </>
        )}
      </div>
    </div>
  );
}
