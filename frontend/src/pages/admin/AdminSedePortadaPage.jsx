import { useCallback, useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { ArrowDown, ArrowUp, CloudUpload, Crown, Eye, Grid2X2, ImageIcon, ImagePlus, Info, Trash2, Upload } from "lucide-react";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { Modal } from "@/components/admin/AdminCards";
import { PlacaSede } from "@/components/carta/PlacaSede";
import "./sede-portada.css";

const TIPOS = ["image/jpeg", "image/png", "image/webp"];
const MAXIMO_MB = 5;
const MAXIMO_FOTOS = 5;

export default function AdminSedePortadaPage() {
  const { sedeId, esSuperAdmin } = useOutletContext();
  if (!sedeId) return <EmptyState title="Elige una sede" description="Selecciona la sede que quieres administrar." />;
  return <PortadaSede key={sedeId} sedeId={sedeId} esSuperAdmin={esSuperAdmin} />;
}

function PortadaSede({ sedeId, esSuperAdmin }) {
  const entrada = useRef(null);
  const operacion = useRef(false);
  const [sede, setSede] = useState(null);
  const [fotos, setFotos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [trabajando, setTrabajando] = useState(false);
  const [arrastrando, setArrastrando] = useState(false);
  const [quitando, setQuitando] = useState(null);
  const [vistaPrevia, setVistaPrevia] = useState(null);
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");

  const cargar = useCallback(async () => {
    setCargando(true);
    setError("");
    try {
      const [sedes, galeria] = await Promise.all([
        esSuperAdmin ? sedeService.listarAdmin() : sedeService.listar(),
        sedeService.listarPortadas(sedeId),
      ]);
      setSede(sedes.find((s) => s.id === sedeId) ?? null);
      setFotos(galeria);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [sedeId, esSuperAdmin]);

  useEffect(() => { cargar(); }, [cargar]);

  const ejecutar = async (accion) => {
    if (operacion.current) return false;
    operacion.current = true;
    setTrabajando(true);
    setError("");
    setExito("");
    try {
      await accion();
      return true;
    } catch (err) {
      setError(getErrorMessage(err));
      return false;
    } finally {
      operacion.current = false;
      setTrabajando(false);
    }
  };

  const subir = (archivos) => {
    if (!archivos.length || operacion.current || cargando) return;
    setExito("");
    if (archivos.length > MAXIMO_FOTOS - fotos.length) {
      setError("La selección supera los espacios disponibles en la galería.");
      return;
    }
    if (archivos.some((archivo) => !TIPOS.includes(archivo.type))) {
      setError("Formato no válido. Usa imágenes JPG, PNG o WebP.");
      return;
    }
    if (archivos.some((archivo) => archivo.size > MAXIMO_MB * 1024 * 1024)) {
      setError("Cada foto debe pesar como máximo " + MAXIMO_MB + " MB.");
      return;
    }
    return ejecutar(async () => {
      let subidas = 0;
      for (const archivo of archivos) {
        setFotos(await sedeService.subirPortada(sedeId, archivo));
        subidas += 1;
        setExito(subidas === 1 ? "1 foto agregada a la galería." : subidas + " fotos agregadas a la galería.");
      }
    });
  };

  const mover = (indice, destino, mensaje = "Orden actualizado.") => {
    const ids = fotos.map((foto) => foto.id);
    const [id] = ids.splice(indice, 1);
    ids.splice(destino, 0, id);
    return ejecutar(async () => {
      setFotos(await sedeService.ordenarPortadas(sedeId, ids));
      setExito(mensaje);
    });
  };

  const quitar = async () => {
    const ok = await ejecutar(async () => {
      setFotos(await sedeService.quitarPortada(sedeId, quitando.foto.id));
      setExito("Foto quitada de la galería.");
    });
    if (ok) setQuitando(null);
  };

  const abrirEliminar = (foto, numero) => {
    setError("");
    setQuitando({ foto, numero });
  };

  const [portada, ...secundarias] = fotos ?? [];
  const llena = fotos?.length >= MAXIMO_FOTOS;
  const puedeSubir = !trabajando && !llena && !cargando;
  const elegirArchivos = () => entrada.current?.click();

  return (
    <div className="sede-portada" data-pantalla="portada-sede">
      <header className="sede-portada-encabezado">
        <span className="sede-portada-icono"><ImageIcon aria-hidden="true" /></span>
        <div><h1>Portada y galería</h1><p>Gestiona la imagen principal y las fotos de tu sede.</p></div>
      </header>
      {fotos && (
        <nav className="sede-portada-nav" aria-label="Secciones de portada y galería">
          <a href="#gestion-portada-principal"><ImageIcon aria-hidden="true" /> Portada principal</a>
          <a href="#gestion-galeria-fotos"><Grid2X2 aria-hidden="true" /> Galería de fotos</a>
        </nav>
      )}

      {error && !quitando && <Alert variant="error">{error}</Alert>}
      {exito && <Alert variant="success">{exito}</Alert>}
      {cargando ? <LoadingPage message="Cargando la galería..." /> : !fotos ? (
        <div><Button variant="outline" onClick={cargar}>Reintentar</Button></div>
      ) : (
        <>
          <input ref={entrada} type="file" multiple accept={TIPOS.join(",")} className="sr-only" aria-label="Elegir foto para la galería" tabIndex={-1}
            onChange={(evento) => {
              const archivos = Array.from(evento.target.files ?? []);
              evento.target.value = "";
              subir(archivos);
            }} />

          <section id="gestion-portada-principal" className="sede-portada-principal" aria-labelledby="gestion-portada-titulo" tabIndex={-1}>
            <div className="sede-portada-foto" data-vista-previa-portada data-foto-galeria={portada ? 1 : undefined}>
              {portada ? (
                <>
                  <img src={portada.url} alt="Foto principal de la sede" />
                  <span className="sede-portada-etiqueta"><Crown aria-hidden="true" /> Portada actual</span>
                </>
              ) : <p className="sede-portada-sin-foto">Fondo de respaldo de la sede</p>}
              {sede && <PlacaSede sede={sede} compacta />}
            </div>
            <div className="sede-portada-detalles">
              <h2 id="gestion-portada-titulo"><ImageIcon aria-hidden="true" /> Portada principal</h2>
              <p>La primera foto de la galería es la portada que ven tus clientes.</p>
              <div className="sede-portada-guia">
                <Info aria-hidden="true" />
                <div>
                  <strong>JPG, PNG o WebP · Hasta {MAXIMO_MB} MB por foto</strong>
                  <p>Te recomendamos fotos horizontales de al menos 1600 px de ancho.</p>
                </div>
              </div>
              <div className="sede-portada-acciones">
                {portada ? (
                  <>
                    <a className="sede-portada-accion-principal" href="#gestion-galeria-fotos"><ImageIcon aria-hidden="true" /> Elegir de la galería</a>
                    <Button variant="outline" onClick={() => setVistaPrevia({ foto: portada, titulo: "Portada principal" })}><Eye aria-hidden="true" /> Ver a tamaño completo</Button>
                    <Button variant="outline" className="sede-portada-quitar" disabled={trabajando} onClick={() => abrirEliminar(portada, 1)} aria-label="Quitar foto 1" data-quitar-portada>
                      <Trash2 aria-hidden="true" /> Quitar
                    </Button>
                  </>
                ) : (
                  <Button variant="orange" disabled={!puedeSubir} onClick={elegirArchivos}><Upload aria-hidden="true" /> Subir portada</Button>
                )}
              </div>
            </div>
          </section>

          <section id="gestion-galeria-fotos" className="sede-portada-galeria" aria-labelledby="gestion-galeria-titulo" tabIndex={-1}>
            <header className="sede-portada-galeria-cabecera">
              <div>
                <h2 id="gestion-galeria-titulo"><Grid2X2 aria-hidden="true" /> Galería de fotos</h2>
                <p data-contador-fotos>{fotos.length} de {MAXIMO_FOTOS} fotos, incluida la portada.</p>
              </div>
              <Button variant="orange" disabled={!puedeSubir} onClick={elegirArchivos} data-subir-portada>
                <ImagePlus aria-hidden="true" /> {trabajando ? "Procesando…" : "Subir fotos"}
              </Button>
            </header>
            {llena && <p className="sede-portada-limite">La galería está llena. Quita una foto para subir otra.</p>}
            {secundarias.length === 0 && portada && <p className="sede-portada-limite">La portada es la única foto. Agrega más imágenes para mostrarlas después.</p>}
            <ul className="sede-portada-grilla" aria-label="Fotos adicionales de la galería">
              {secundarias.map((foto, indice) => {
                const numero = indice + 2;
                return (
                  <li key={foto.id} className="sede-portada-tarjeta" data-foto-galeria={numero}>
                    <button className="sede-portada-miniatura" type="button" aria-label={"Ver foto " + numero + " a tamaño completo"}
                      onClick={() => setVistaPrevia({ foto, titulo: "Foto " + numero + " de la galería" })}>
                      <img src={foto.url} alt={"Foto " + numero + " de la galería"} loading="lazy" />
                      <span className="sede-portada-etiqueta"><Eye aria-hidden="true" /> Foto {numero}</span>
                    </button>
                    <div className="sede-portada-acciones">
                      <Button variant="outline" size="sm" disabled={trabajando} onClick={() => mover(indice + 1, 0, "Portada actualizada.")} aria-label={"Usar foto " + numero + " como portada"}><Crown aria-hidden="true" /> Usar como portada</Button>
                      <Button variant="outline" size="sm" disabled={trabajando || numero === 2} onClick={() => mover(indice + 1, indice)} aria-label={"Subir foto " + numero}><ArrowUp aria-hidden="true" /></Button>
                      <Button variant="outline" size="sm" disabled={trabajando || numero === fotos.length} onClick={() => mover(indice + 1, indice + 2)} aria-label={"Bajar foto " + numero}><ArrowDown aria-hidden="true" /></Button>
                      <Button variant="outline" size="sm" disabled={trabajando} className="sede-portada-quitar" onClick={() => abrirEliminar(foto, numero)} aria-label={"Quitar foto " + numero} data-quitar-portada><Trash2 aria-hidden="true" /></Button>
                    </div>
                  </li>
                );
              })}
              {!llena && (
                <li className="sede-portada-zona">
                  <button type="button" className="sede-portada-soltador" data-arrastrando={arrastrando} disabled={!puedeSubir} onClick={elegirArchivos}
                    onDragOver={(evento) => { evento.preventDefault(); if (puedeSubir) setArrastrando(true); }}
                    onDragLeave={(evento) => { if (!evento.currentTarget.contains(evento.relatedTarget)) setArrastrando(false); }}
                    onDrop={(evento) => {
                      evento.preventDefault();
                      setArrastrando(false);
                      if (puedeSubir) subir(Array.from(evento.dataTransfer.files));
                    }}>
                    <CloudUpload aria-hidden="true" />
                    <strong>Arrastra y suelta tus fotos aquí</strong>
                    <span>o selecciona archivos</span>
                  </button>
                </li>
              )}
            </ul>
          </section>
        </>
      )}

      <Modal open={Boolean(vistaPrevia)} onClose={() => setVistaPrevia(null)} title={vistaPrevia?.titulo ?? "Vista previa"} ancho="max-w-6xl">
        {vistaPrevia && <img className="sede-portada-foto-completa" src={vistaPrevia.foto.url} alt={vistaPrevia.titulo} />}
      </Modal>
      <Modal open={Boolean(quitando)} onClose={() => { if (!trabajando) setQuitando(null); }} title={quitando?.numero === 1 ? "Quitar la portada" : "Quitar foto " + quitando?.numero}>
        {quitando && (
          <div className="space-y-4">
            {error && <Alert variant="error">{error}</Alert>}
            <p>{quitando.numero !== 1 ? "La foto se quitará de la galería." : secundarias.length ? "La siguiente foto de la galería pasará a ser la portada." : "La sede mostrará su fondo de respaldo."}</p>
            <div className="sede-portada-acciones">
              <Button variant="ghost" onClick={() => setQuitando(null)} disabled={trabajando}>Cancelar</Button>
              <Button variant="destructive" onClick={quitar} disabled={trabajando} data-confirmar-quitar-portada>Sí, quitar</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
