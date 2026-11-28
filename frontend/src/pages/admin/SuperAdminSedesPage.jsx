import { formatearHora12, formatearHorario12 } from "@/utils/fechaHora";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { CircleCheck, CircleX, Clock3, Eye, MapPin, Pencil, Phone, Plus, Power, Search, Store } from "lucide-react";
import { sedeService } from "@/services/sedeService";
import { getErrorMessage } from "@/services/api";
import { sedeSchema } from "@/schemas/sedeSchema";
import { Modal } from "@/components/admin/AdminCards";
import { normalizarTexto } from "@/utils/busqueda";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { InputCelular } from "@/components/ui/InputCelular";
import { formatearTelefono, mascaraCelular } from "@/utils/peru";
import { FormField } from "@/components/ui/Label";
import { EmptyState, LoadingPage, Alert, Spinner } from "@/components/ui/Spinner";
import { SuperAdminResumen } from "./SuperAdminResumen";
import { SuperAdminTitulo } from "./SuperAdminTitulo";

/**
 * /super-admin/sedes — CRUD de sedes (RF-ADM-01). Desactivar una sede la
 * saca del selector de sede del cliente y de la carta pública (RF-MEN-00,
 * `sede_service.listar_sedes_activas`), sin borrar sus datos.
 */
// Teléfono de sede: celular (987 654 321) o fijo con código de ciudad (066 312 345); solo se limpia lo que no es dígito.
const mascaraTelefonoSede = (valor) => (String(valor).trim().startsWith("0") ? String(valor).replace(/[^\d\s()+-]/g, "").slice(0, 16) : mascaraCelular(valor));

const FILTROS_SEDE = [
  { id: "todas", etiqueta: "Todas", icono: Store },
  { id: "activas", etiqueta: "Activas", icono: CircleCheck },
  { id: "inactivas", etiqueta: "Inactivas", icono: CircleX },
];

function EstadoSede({ activa }) {
  const Icono = activa ? CircleCheck : CircleX;
  return <span className="super-admin-insignia" data-activa={activa}><Icono aria-hidden="true" /> {activa ? "Activa" : "Inactiva"}</span>;
}

export default function SuperAdminSedesPage() {
  const [sedes, setSedes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorCarga, setErrorCarga] = useState("");
  const [errorEstado, setErrorEstado] = useState("");
  const [errorFormulario, setErrorFormulario] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editando, setEditando] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [idsEnVuelo, setIdsEnVuelo] = useState(new Set());
  const [detalle, setDetalle] = useState(null);
  const [filtro, setFiltro] = useState("activas");
  const [busqueda, setBusqueda] = useState("");
  const [aviso, setAviso] = useState("");
  const filtrosRef = useRef(null);
  const totalActivas = sedes.filter((sede) => sede.activa).length;
  const conteos = { todas: sedes.length, activas: totalActivas, inactivas: sedes.length - totalActivas };
  const texto = normalizarTexto(busqueda);
  const visibles = sedes.filter((sede) => (
    (filtro === "todas" || sede.activa === (filtro === "activas")) &&
    (!texto || normalizarTexto(sede.nombre).includes(texto) || normalizarTexto(sede.direccion).includes(texto))
  ));

  const form = useForm({ resolver: zodResolver(sedeSchema) });

  const cargar = async () => {
    setLoading(true);
    setErrorCarga("");
    try {
      setSedes(await sedeService.listarAdmin());
    } catch (err) {
      setErrorCarga(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    cargar();
  }, []);

  const abrirCrear = () => {
    setEditando(null);
    setErrorFormulario("");
    form.reset({ nombre: "", direccion: "", telefono: "", hora_apertura: "11:00", hora_cierre: "22:00" });
    setModalOpen(true);
  };

  const abrirEditar = (sede) => {
    setEditando(sede);
    setErrorFormulario("");
    form.reset({
      nombre: sede.nombre,
      direccion: sede.direccion,
      telefono: sede.telefono || "",
      hora_apertura: sede.hora_apertura,
      hora_cierre: sede.hora_cierre,
    });
    setModalOpen(true);
  };

  const onSubmit = async (datos) => {
    setSubmitting(true);
    setErrorFormulario("");
    try {
      const sede = editando ? await sedeService.actualizar(editando.id, datos) : await sedeService.crear(datos);
      setSedes((prev) => editando ? prev.map((item) => item.id === sede.id ? sede : item) : [...prev, sede]);
      setAviso(editando ? `Se guardaron los cambios de ${sede.nombre}.` : `Se creó ${sede.nombre}.`);
      if (!editando) {
        setFiltro("activas");
        setBusqueda("");
      }
      setModalOpen(false);
    } catch (err) {
      if (err.response?.data?.campo === "nombre") {
        form.setError("nombre", { message: err.response.data.error });
      } else {
        setErrorFormulario(getErrorMessage(err));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const toggleActiva = async (sede, boton) => {
    setErrorEstado("");
    setIdsEnVuelo((prev) => new Set(prev).add(sede.id));
    try {
      const actualizada = await sedeService.cambiarEstado(sede.id, !sede.activa);
      const filtroActivo = filtrosRef.current?.querySelector("[aria-pressed='true']");
      if (filtroActivo?.dataset.filtro === (sede.activa ? "activas" : "inactivas") &&
          (document.activeElement === boton || document.activeElement === document.body)) {
        filtroActivo.focus();
      }
      setSedes((prev) => prev.map((s) => (s.id === sede.id ? actualizada : s)));
      setAviso(`${actualizada.nombre} ${actualizada.activa ? "activada" : "desactivada"}.`);
    } catch (err) {
      setErrorEstado(getErrorMessage(err));
    } finally {
      setIdsEnVuelo((prev) => {
        const copia = new Set(prev);
        copia.delete(sede.id);
        return copia;
      });
    }
  };

  return (
    <div className="super-admin-sedes">
      <SuperAdminResumen totalSedes={loading ? undefined : errorCarga ? null : sedes.length} totalActivas={!loading && !errorCarga ? totalActivas : undefined} />

      <SuperAdminTitulo
        titulo="Sedes"
        descripcion="Administra las sedes de Raíz Andina."
        icono={Store}
        acciones={(
          <Button variant="orange" onClick={abrirCrear} disabled={loading || Boolean(errorCarga)}>
            <Plus className="h-5 w-5" aria-hidden="true" /> Nueva sede
          </Button>
        )}
      />

      <div role="status">{aviso && <p className="super-admin-aviso">{aviso}</p>}</div>
      {errorEstado && <Alert>{errorEstado}</Alert>}
      {errorCarga && (
        <Alert>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p>{errorCarga}</p>
            <Button variant="outline" size="sm" onClick={cargar}>Reintentar</Button>
          </div>
        </Alert>
      )}

      {!loading && !errorCarga && (
        <div className="super-admin-filtros-sede">
          <div ref={filtrosRef} className="super-admin-estados-sede" role="group" aria-label="Estado de la sede">
            {FILTROS_SEDE.map(({ id, etiqueta, icono: Icono }) => (
              <button
                key={id}
                type="button"
                data-filtro={id}
                aria-pressed={filtro === id}
                aria-label={`Ver ${etiqueta.toLowerCase()} (${conteos[id]})`}
                onClick={() => setFiltro(id)}
              >
                <Icono aria-hidden="true" /> {etiqueta} ({conteos[id]})
              </button>
            ))}
          </div>
          <label className="super-admin-buscar-sede">
            <span className="sr-only">Buscar sede por nombre o dirección</span>
            <Search aria-hidden="true" />
            <Input type="search" placeholder="Buscar por nombre o dirección" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
          </label>
        </div>
      )}

      {loading && <LoadingPage message="Cargando sedes…" />}
      {!loading && !errorCarga && (visibles.length === 0 ? (
        <EmptyState
          icon={Store}
          title={sedes.length === 0 ? "Todavía no hay sedes" : "No hay sedes para estos filtros"}
          description={sedes.length === 0 ? "Crea la primera sede para que los clientes puedan consultar la carta." : "Prueba otra búsqueda o selecciona otro estado."}
        />
      ) : (
        <ul className="super-admin-lista-sedes" aria-label="Sedes encontradas">
          {visibles.map((s) => {
            const enVuelo = idsEnVuelo.has(s.id);
            return (
              <li key={s.id} className="super-admin-sede" data-sede={s.nombre} data-activa={s.activa}>
                <div className="super-admin-sede-identidad">
                  <span className="super-admin-emblema" aria-hidden="true"><Store /></span>
                  <div className="min-w-0">
                    <div className="super-admin-sede-nombre">
                      <h3>{s.nombre}</h3>
                      <EstadoSede activa={s.activa} />
                    </div>
                    <ul className="super-admin-sede-datos" aria-label="Ubicación y horario">
                      <li><MapPin aria-hidden="true" /> {s.direccion}</li>
                      <li><Clock3 aria-hidden="true" /> {formatearHorario12(s.hora_apertura, s.hora_cierre)}</li>
                      {s.telefono && <li><Phone aria-hidden="true" /> {formatearTelefono(s.telefono)}</li>}
                    </ul>
                  </div>
                </div>
                <div className="super-admin-sede-acciones">
                  <Button variant="outline" size="sm" onClick={() => setDetalle(s)} disabled={enVuelo} aria-label={`Ver detalles de ${s.nombre}`}>
                    <Eye className="h-4 w-4" aria-hidden="true" /> Ver detalles
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    className="super-admin-editar"
                    onClick={() => abrirEditar(s)}
                    disabled={enVuelo}
                    aria-label={`Editar sede ${s.nombre}`}
                  >
                    <Pencil className="h-4 w-4" aria-hidden="true" />
                    Editar
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={(evento) => toggleActiva(s, evento.currentTarget)}
                    disabled={enVuelo}
                    className={s.activa ? "super-admin-desactivar" : "super-admin-activar"}
                    aria-label={`${s.activa ? "Desactivar" : "Activar"} sede ${s.nombre}`}
                  >
                    {enVuelo ? <Spinner size="sm" /> : <Power className="h-4 w-4" aria-hidden="true" />}
                    {s.activa ? "Desactivar" : "Activar"}
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      ))}

      <Modal open={Boolean(detalle)} onClose={() => setDetalle(null)} title={detalle ? `Detalles de ${detalle.nombre}` : "Detalles de sede"}>
        {detalle && (
          <dl className="super-admin-ficha-sede">
            <div><dt>Estado</dt><dd><EstadoSede activa={detalle.activa} /></dd></div>
            <div><dt>Dirección</dt><dd>{detalle.direccion}</dd></div>
            <div><dt>Horario</dt><dd>{formatearHorario12(detalle.hora_apertura, detalle.hora_cierre)}</dd></div>
            <div><dt>Teléfono</dt><dd>{detalle.telefono ? formatearTelefono(detalle.telefono) : "Sin registrar"}</dd></div>
          </dl>
        )}
      </Modal>

      <Modal open={modalOpen} onClose={() => { if (!submitting) setModalOpen(false); }} title={editando ? "Editar sede" : "Nueva sede"}>
        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
          {errorFormulario && <Alert>{errorFormulario}</Alert>}
          <FormField label="Nombre" required error={form.formState.errors.nombre?.message}>
            <Input {...form.register("nombre")} />
          </FormField>
          <FormField label="Dirección" required error={form.formState.errors.direccion?.message}>
            <Input {...form.register("direccion")} />
          </FormField>
          <FormField label="Teléfono" error={form.formState.errors.telefono?.message}>
            <InputCelular {...form.register("telefono")} mascara={mascaraTelefonoSede} error={form.formState.errors.telefono} />
          </FormField>
          <div className="grid gap-4 min-[480px]:grid-cols-2">
            <div>
              <FormField label="Hora de apertura" required error={form.formState.errors.hora_apertura?.message}>
                <Input type="time" {...form.register("hora_apertura")} />
              </FormField>
              {formatearHora12(form.watch("hora_apertura")) && (
                <p className="mt-1 text-sm text-brand-muted" data-hora-12>{formatearHora12(form.watch("hora_apertura"))}</p>
              )}
            </div>
            <div>
              <FormField label="Hora de cierre" required error={form.formState.errors.hora_cierre?.message}>
                <Input type="time" {...form.register("hora_cierre")} />
              </FormField>
              {formatearHora12(form.watch("hora_cierre")) && (
                <p className="mt-1 text-sm text-brand-muted" data-hora-12>{formatearHora12(form.watch("hora_cierre"))}</p>
              )}
            </div>
          </div>
          <Button type="submit" variant="orange" className="w-full" disabled={submitting}>
            {submitting ? <Spinner size="sm" /> : editando ? "Guardar cambios" : "Crear sede"}
          </Button>
        </form>
      </Modal>
    </div>
  );
}
