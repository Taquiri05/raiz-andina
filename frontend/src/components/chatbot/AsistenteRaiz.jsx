import { useEffect, useRef, useState } from "react";
import { Armchair, CalendarDays, Coins, Info, Minus, RotateCcw, Send, Sparkles, Utensils, X } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import api, { getErrorMessage } from "@/services/api";
import { useSedeStore } from "@/store/sedeStore";
import { useAuthStore } from "@/store/authStore";
import { formatearPrecio } from "@/utils/formatters";
import robotChef from "./robot-chef.svg";
import "./asistente-raiz.css";

const RUTAS = new Set(["/", "/takeaway", "/elegir-sede"]);
const ENLACES = new Set(["/#carta", "/reservas", "/takeaway"]);
const SUGERENCIAS = [
  { icono: Utensils, pregunta: "¿Qué platos hay en la carta?" },
  { icono: Coins, pregunta: "Tengo 30 soles, ¿qué me recomiendas?" },
  { icono: CalendarDays, pregunta: "¿Cuáles son los horarios?" },
  { icono: Armchair, pregunta: "¿Cómo puedo reservar una mesa?" },
];
const BIENVENIDA = {
  titulo: "¡Hola! Soy el Asistente de Raíz Andina.",
  mensaje: "Puedo ayudarte con la carta, precios, horarios, reservas, Takeaway y recomendaciones según tu presupuesto.",
};

function TarjetasPlatos({ platos }) {
  if (!platos?.length) return null;
  return (
    <ul className="asistente-platos">
      {platos.map((plato) => (
        <li key={plato.id}>
          {plato.imagen && <img src={plato.imagen} alt="" loading="lazy" />}
          <div>
            <strong>{plato.nombre}</strong>
            <p className="asistente-precio">
              {formatearPrecio(Number(plato.precio))}{plato.cantidad ? " × " + plato.cantidad : ""}
              {plato.subtotal != null && ` · Subtotal ${formatearPrecio(Number(plato.subtotal))}`}
            </p>
            {!plato.disponible && <p className="asistente-agotado">No disponible</p>}
            {plato.descripcion && <p>{plato.descripcion}</p>}
          </div>
        </li>
      ))}
    </ul>
  );
}

function MensajeAsistente({ respuesta }) {
  return (
    <div className="asistente-respuesta">
      <img className="asistente-avatar" src={robotChef} alt="" />
      <div className="asistente-mensaje">
        {respuesta.titulo && <p className="asistente-saludo">{respuesta.titulo}</p>}
        <p>{respuesta.mensaje}</p>
        {respuesta.alternativas?.length ? (
          respuesta.alternativas.map((opcion, indice) => (
            <section key={indice} aria-label={`Opción ${indice + 1}`}>
              <strong>Opción {indice + 1} · {opcion.personas === 1 ? "1 persona" : `${opcion.personas} personas`}</strong>
              <TarjetasPlatos platos={opcion.productos} />
              <strong>Total · {formatearPrecio(Number(opcion.total))}</strong>
              {opcion.restante != null && <p>Presupuesto restante · {formatearPrecio(Number(opcion.restante))}</p>}
            </section>
          ))
        ) : (
          <>
            <TarjetasPlatos platos={respuesta.productos} />
            {respuesta.total != null && <strong>Total · {formatearPrecio(Number(respuesta.total))}</strong>}
          </>
        )}
        {respuesta.accesos?.filter(({ ruta }) => ENLACES.has(ruta)).map(({ ruta, texto }) => (
          <Link className="asistente-enlace" to={ruta} key={ruta}>{texto}</Link>
        ))}
      </div>
    </div>
  );
}

function Conversacion({ sedeId }) {
  const [activo, setActivo] = useState(false);
  const [abierto, setAbierto] = useState(false);
  const [historial, setHistorial] = useState([BIENVENIDA]);
  const [texto, setTexto] = useState("");
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);
  const conversacion = useRef(null);
  const tarea = useRef(null);
  const lista = useRef(null);
  const campo = useRef(null);
  const abrir = useRef(null);
  const panel = useRef(null);

  useEffect(() => {
    const control = new AbortController();
    api.get("/chatbot/estado", { signal: control.signal }).then(({ data }) => {
      if (!control.signal.aborted) setActivo(data.habilitado === true);
    }).catch(() => {});
    return () => {
      control.abort();
      tarea.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (abierto) campo.current?.focus({ preventScroll: true });
  }, [abierto]);

  useEffect(() => {
    const viewport = window.visualViewport;
    const elemento = abierto ? panel.current : abrir.current;
    if (!activo || !viewport || !elemento) return;

    function ajustarAreaVisible() {
      elemento.style.setProperty("--asistente-area-visible", viewport.height + "px");
      elemento.style.setProperty("--asistente-ancho-visible", viewport.width + "px");
      elemento.style.setProperty("--asistente-inicio-visible", viewport.offsetLeft + "px");
      elemento.style.setProperty("--asistente-superior-visible", viewport.offsetTop + "px");
      elemento.style.setProperty("--asistente-teclado", Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop) + "px");
    }

    ajustarAreaVisible();
    viewport.addEventListener("resize", ajustarAreaVisible);
    viewport.addEventListener("scroll", ajustarAreaVisible);
    return () => {
      viewport.removeEventListener("resize", ajustarAreaVisible);
      viewport.removeEventListener("scroll", ajustarAreaVisible);
    };
  }, [abierto, activo]);

  useEffect(() => {
    if (lista.current) lista.current.scrollTop = lista.current.scrollHeight;
  }, [historial, abierto, cargando, error]);

  function reiniciar() {
    tarea.current?.abort();
    tarea.current = null;
    conversacion.current = null;
    setHistorial([BIENVENIDA]);
    setTexto("");
    setError("");
    setCargando(false);
  }

  function cerrar(limpiar = false) {
    if (limpiar) reiniciar();
    setAbierto(false);
    requestAnimationFrame(() => abrir.current?.focus({ preventScroll: true }));
  }

  async function enviar(pregunta) {
    const mensaje = pregunta.trim();
    if (!mensaje || mensaje.length > 480 || tarea.current) return;
    const control = new AbortController();
    tarea.current = control;
    setCargando(true);
    setError("");
    setTexto("");
    setHistorial((prev) => [...prev, { usuario: true, mensaje }].slice(-16));
    try {
      const { data } = await api.post("/chatbot/conversacion", {
        mensaje, sede_id: sedeId ?? null, conversacion: conversacion.current,
      }, { signal: control.signal });
      if (control.signal.aborted) return;
      conversacion.current = data.conversacion;
      setHistorial((prev) => [...prev, data].slice(-16));
    } catch (err) {
      if (!control.signal.aborted) setError(getErrorMessage(err));
    } finally {
      if (tarea.current === control) {
        tarea.current = null;
        setCargando(false);
        campo.current?.focus({ preventScroll: true });
      }
    }
  }

  if (!activo) return null;
  if (!abierto) {
    return (
      <button ref={abrir} className="asistente-lanzador" type="button" onClick={() => setAbierto(true)} aria-label="Abrir Asistente Raíz Andina">
        <img src={robotChef} alt="" />
        <span className="asistente-ayuda" aria-hidden="true">Pregúntale a nuestra IA</span>
      </button>
    );
  }

  return (
    <section ref={panel} className="asistente-panel" aria-labelledby="asistente-titulo"
      onKeyDown={(e) => { if (e.key === "Escape") cerrar(); }}>
      <header className="asistente-cabecera">
        <img className="asistente-avatar" src={robotChef} alt="" />
        <div className="asistente-identidad">
          <h2 id="asistente-titulo">Asistente Raíz Andina</h2>
          <p className="asistente-estado" title="El asistente está habilitado"><span aria-hidden="true" />Disponible</p>
        </div>
        <button type="button" onClick={() => { reiniciar(); campo.current?.focus({ preventScroll: true }); }} aria-label="Nueva conversación"><RotateCcw aria-hidden="true" /></button>
        <button type="button" onClick={() => cerrar()} aria-label="Minimizar"><Minus aria-hidden="true" /></button>
        <button type="button" onClick={() => cerrar(true)} aria-label="Cerrar asistente"><X aria-hidden="true" /></button>
      </header>
      <div ref={lista} className="asistente-historial" role="log" aria-live="polite" aria-relevant="additions">
        {historial.map((m, i) => m.usuario
          ? <p className="asistente-usuario" key={"u" + i + m.mensaje}>{m.mensaje}</p>
          : <MensajeAsistente respuesta={m} key={"a" + i + m.mensaje} />)}
        {historial.length === 1 && (
          <div className="asistente-inicio">
            <p>Puedes preguntarme</p>
            <div className="asistente-sugerencias">
              {SUGERENCIAS.map(({ icono: Icono, pregunta }) => (
                <button type="button" key={pregunta} onClick={() => enviar(pregunta)}>
                  <Icono aria-hidden="true" /><span>{pregunta}</span>
                </button>
              ))}
            </div>
          </div>
        )}
        {cargando && <p className="asistente-procesando" role="status">Consultando…</p>}
        {error && <p className="asistente-error" role="alert">{error}</p>}
      </div>
      <form className="asistente-formulario" onSubmit={(e) => { e.preventDefault(); enviar(texto); }}>
        <label className="sr-only" htmlFor="asistente-pregunta">Escribe tu consulta</label>
        <div className="asistente-campo">
          <Sparkles aria-hidden="true" />
          <input ref={campo} id="asistente-pregunta" placeholder="Escribe tu consulta…" value={texto}
            onChange={(e) => setTexto(e.target.value)} maxLength={480} autoComplete="off"
            aria-describedby="asistente-privacidad" />
        </div>
        <button type="submit" aria-label="Enviar consulta" disabled={!texto.trim() || cargando}><Send aria-hidden="true" /></button>
        <p id="asistente-privacidad"><Info aria-hidden="true" />Evita compartir datos personales.</p>
      </form>
    </section>
  );
}

export default function AsistenteRaiz() {
  const { pathname } = useLocation();
  const usuario = useAuthStore((s) => s.usuario);
  const sedeId = useSedeStore((s) => s.sedeId);
  if (!RUTAS.has(pathname) || (usuario && usuario.rol !== "CLIENTE")) return null;
  return <Conversacion key={sedeId ?? "sin-sede"} sedeId={sedeId} />;
}
