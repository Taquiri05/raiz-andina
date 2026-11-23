import { useCallback, useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { ArrowDown, ArrowUp, ImagePlus, Trash2 } from "lucide-react";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent } from "@/components/ui/Card";
import { Alert, EmptyState, LoadingPage } from "@/components/ui/Spinner";
import { PlacaSede } from "@/components/carta/PlacaSede";
import { PanelTitulo } from "@/components/admin/PanelTitulo";

const TIPOS = ["image/jpeg", "image/png", "image/webp"];
const MAXIMO_MB = 5;
const MAXIMO_FOTOS = 5;

/** /admin/sede/portada — Portada y galería: hasta 5 fotos que rotan en la cabecera de la carta del cliente. */
export default function AdminSedePortadaPage() {
  const { sedeId, esSuperAdmin } = useOutletContext();
  const entrada = useRef(null);
  const [sede, setSede] = useState(null);
  const [fotos, setFotos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [trabajando, setTrabajando] = useState(false);
  const [quitando, setQuitando] = useState(null); // id de la foto pendiente de confirmar
  const [error, setError] = useState("");
  const [exito, setExito] = useState("");

  const cargar = useCallback(async () => {
    if (!sedeId) return;
    setCargando(true);
    setError("");
    try {
      const sedes = await (esSuperAdmin ? sedeService.listarAdmin() : sedeService.listar());
      setSede(sedes.find((s) => s.id === sedeId) ?? null);
      setFotos(await sedeService.listarPortadas(sedeId));
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setCargando(false);
    }
  }, [sedeId, esSuperAdmin]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  const ejecutar = async (accion, mensajeExito) => {
    setTrabajando(true);
    setError("");
    setExito("");
    try {
      setFotos(await accion());
      setExito(mensajeExito);
      return true;
    } catch (err) {
      setError(getErrorMessage(err));
      return false;
    } finally {
      setTrabajando(false);
    }
  };

  const subir = async (e) => {
    const archivo = e.target.files?.[0];
    e.target.value = "";
    setExito("");
    setQuitando(null);
    if (!archivo) return;
    if (!TIPOS.includes(archivo.type)) return setError("Formato no válido. Usa una imagen JPG, PNG o WebP.");
    if (archivo.size > MAXIMO_MB * 1024 * 1024) return setError(`La imagen pesa más de ${MAXIMO_MB} MB. Elige una más liviana.`);
    await ejecutar(() => sedeService.subirPortada(sedeId, archivo), "Foto agregada a la galería.");
  };

  const mover = (indice, delta) => {
    const ids = fotos.map((f) => f.id);
    const [id] = ids.splice(indice, 1);
    ids.splice(indice + delta, 0, id);
    return ejecutar(() => sedeService.ordenarPortadas(sedeId, ids), "Orden actualizado.");
  };

  const quitar = async (foto) => {
    const ok = await ejecutar(() => sedeService.quitarPortada(sedeId, foto.id), "Foto quitada de la galería.");
    if (ok) setQuitando(null);
  };

  if (!sedeId) return <EmptyState title="Elige una sede" description="Selecciona la sede que quieres administrar." />;
  if (cargando) return <LoadingPage message="Cargando la galería..." />;

  const llena = fotos.length >= MAXIMO_FOTOS;

  return (
    <div className="w-full min-w-0 space-y-5" data-pantalla="portada-sede">
      <PanelTitulo titulo="Portada y galería">Estas fotos rotan en la cabecera de tu carta; la primera lleva el nombre, la dirección y el horario de la sede. Usa fotos horizontales de 1600 px de ancho o más (JPG, PNG o WebP, máximo {MAXIMO_MB} MB cada una). Puedes subir hasta {MAXIMO_FOTOS}. Sin fotos se muestra el fondo de cerros andinos.</PanelTitulo>

      {error && <Alert variant="error">{error}</Alert>}
      {exito && <Alert variant="success">{exito}</Alert>}

      <Card>
        <CardContent className="space-y-4 p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm font-semibold text-brand-ink" data-contador-fotos>
              {fotos.length} de {MAXIMO_FOTOS} fotos
            </p>
            <input ref={entrada} type="file" accept={TIPOS.join(",")} className="sr-only" aria-label="Elegir foto para la galería" onChange={subir} tabIndex={-1} />
            <Button type="button" variant="orange" disabled={trabajando || llena} onClick={() => entrada.current?.click()} className="w-full sm:w-auto" data-subir-portada>
              <ImagePlus className="h-4 w-4" aria-hidden="true" />
              {trabajando ? "Procesando…" : "Subir foto"}
            </Button>
          </div>
          {llena && <p className="text-sm text-brand-muted">La galería está llena: quita una foto para subir otra.</p>}

          {fotos.length === 0 ? (
            <div
              className="relative flex aspect-[6/5] items-center justify-center overflow-hidden rounded-xl border border-brand-line bg-gradient-to-b from-[#2E1C12] via-[#5a2f1c] to-[#c4742f] sm:aspect-[3.2/1]"
              data-vista-previa-portada
            >
              <p className="px-4 text-center text-sm text-brand-cream">Sin fotos: la carta usa el fondo de cerros andinos</p>
              {sede && <PlacaSede sede={sede} compacta />}
            </div>
          ) : (
            <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2" aria-label="Fotos de la galería">
              {fotos.map((foto, indice) => (
                <li key={foto.id} data-foto-galeria={indice + 1} className="space-y-2">
                  <div className="relative aspect-video overflow-hidden rounded-xl border border-brand-line bg-brand-cream" {...(indice === 0 ? { "data-vista-previa-portada": true } : {})}>
                    <img src={foto.url} alt={`Foto ${indice + 1} de la galería`} className="h-full w-full object-cover object-center" loading="lazy" />
                    {indice === 0 && sede && (
                      <>
                        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-3/5 bg-gradient-to-t from-brand-ink/55 to-transparent" />
                        <PlacaSede sede={sede} compacta />
                      </>
                    )}
                    <span className="absolute left-2 top-2">
                      <Badge variant={indice === 0 ? "warning" : "info"}>{indice === 0 ? "Portada principal" : `Foto ${indice + 1}`}</Badge>
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="sm" disabled={trabajando || indice === 0} onClick={() => mover(indice, -1)} aria-label={`Subir foto ${indice + 1}`}>
                      <ArrowUp className="h-4 w-4" aria-hidden="true" />
                      Subir
                    </Button>
                    <Button variant="outline" size="sm" disabled={trabajando || indice === fotos.length - 1} onClick={() => mover(indice, 1)} aria-label={`Bajar foto ${indice + 1}`}>
                      <ArrowDown className="h-4 w-4" aria-hidden="true" />
                      Bajar
                    </Button>
                    {quitando === foto.id ? (
                      <div className="flex gap-2" role="group" aria-label={`Confirmar quitar la foto ${indice + 1}`}>
                        <Button variant="destructive" size="sm" disabled={trabajando} onClick={() => quitar(foto)} data-confirmar-quitar-portada>
                          Sí, quitar
                        </Button>
                        <Button variant="ghost" size="sm" disabled={trabajando} onClick={() => setQuitando(null)}>
                          Cancelar
                        </Button>
                      </div>
                    ) : (
                      <Button variant="outline" size="sm" disabled={trabajando} onClick={() => setQuitando(foto.id)} aria-label={`Quitar foto ${indice + 1}`} data-quitar-portada>
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                        Quitar
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
